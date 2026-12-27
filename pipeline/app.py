from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import classify, launcher, store
from .config import settings
from .models import SkillInput

app = FastAPI(title="Skill Guard", version="1.0.0")
STATIC = Path(__file__).parent / "static"


@app.middleware("http")
async def refuse_cross_site_writes(request: Request, call_next):
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        site = request.headers.get("sec-fetch-site")
        if site is not None and site not in ("same-origin", "none"):
            return JSONResponse({"detail": "Requête inter-site refusée"}, status_code=403)
    return await call_next(request)


def _public(rec: dict) -> dict:
    return {k: v for k, v in rec.items() if k != "resume_url"} | {"awaiting_n8n": bool(rec.get("resume_url"))}


def _require(sub_id: str) -> dict:
    rec = store.get(sub_id)
    if rec is None:
        raise HTTPException(404, "Soumission inconnue")
    return rec


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "threshold": settings.risk_threshold, "model": settings.slm_model}


@app.get("/api/config")
def config() -> dict:
    return {
        "threshold": settings.risk_threshold,
        "model": settings.slm_model,
        "slm_enabled": settings.slm_enabled,
        "launch_mode": settings.launch_mode,
    }


@app.get("/api/examples")
def examples() -> list[dict]:
    out = []
    for skill in sorted(settings.skills_dir.glob("*/skill.py")):
        out.append({"name": skill.parent.name, "code": skill.read_text()})
    return out


@app.post("/api/analyze")
def analyze(skill: SkillInput) -> dict:
    """Steps 2 and 3: SLM + static analysis, then threshold classification."""
    analysis = classify.analyze(skill.name, skill.code)
    rec = store.create(skill.name, skill.code, analysis.model_dump())
    return {"id": rec["id"], "name": rec["name"], "status": rec["status"], **analysis.model_dump()}


class ReviewRequest(BaseModel):
    resume_url: str | None = None


@app.post("/api/submissions/{sub_id}/review")
def open_review(sub_id: str, body: ReviewRequest, request: Request) -> dict:
    rec = _require(sub_id)
    if rec["status"] != "needs_review":
        raise HTTPException(409, f"Pas de revue possible dans l'état « {rec['status']} »")
    store.update(sub_id, status="pending_review", resume_url=body.resume_url)
    return {"id": sub_id, "status": "pending_review", "review_path": f"/#{sub_id}"}


class Decision(BaseModel):
    decision: Literal["approve", "reject"]
    reviewer: str = Field(default="anonyme", max_length=80)
    comment: str = Field(default="", max_length=500)


@app.post("/api/submissions/{sub_id}/decision")
async def decide(sub_id: str, body: Decision) -> dict:
    rec = _require(sub_id)
    if rec["status"] not in ("needs_review", "pending_review"):
        raise HTTPException(409, f"Décision déjà prise (état « {rec['status']} »)")
    status = "approved" if body.decision == "approve" else "rejected"
    rec = store.update(sub_id, status=status, decision=body.model_dump())

    resumed = None
    if rec.get("resume_url"):
        # n8n builds the resume URL from its public base; reach it through the internal network instead.
        parts = urlsplit(rec["resume_url"])
        target = f"{settings.n8n_internal_url}{parts.path}" + (f"?{parts.query}" if parts.query else "")
        async with httpx.AsyncClient(timeout=30) as client:
            try:
                r = await client.post(target, json={"submission_id": sub_id, **body.model_dump()})
                resumed = r.status_code < 400
            except httpx.HTTPError:
                resumed = False
    return {"id": sub_id, "status": status, "n8n_resumed": resumed}


@app.post("/api/submissions/{sub_id}/launch")
def launch(sub_id: str) -> dict:
    """Step 4: run the skill, but only if it was allowed outright or approved by a human."""
    rec = _require(sub_id)
    if rec["status"] not in ("allowed", "approved"):
        raise HTTPException(403, f"Lancement refusé : le skill est dans l'état « {rec['status']} »")
    result = launcher.launch(rec["name"], rec["code"])
    store.update(sub_id, status="launched", launch=result)
    return {"id": sub_id, "status": "launched", "launch": result}


@app.get("/api/submissions")
def submissions() -> list[dict]:
    return [_public(r) for r in store.all_records()]


@app.get("/api/submissions/{sub_id}")
def submission(sub_id: str) -> dict:
    return _public(_require(sub_id))


@app.post("/api/submit")
async def submit(skill: SkillInput) -> JSONResponse:
    """Entry point used by the dashboard: hands the skill to the n8n workflow (step 1)."""
    url = f"{settings.n8n_internal_url}/webhook/{settings.n8n_webhook_path}"
    async with httpx.AsyncClient(timeout=settings.slm_timeout + 60) as client:
        try:
            r = await client.post(url, json=skill.model_dump())
        except httpx.HTTPError as exc:
            raise HTTPException(502, f"Workflow n8n injoignable : {exc}") from exc
    try:
        payload = r.json()
    except ValueError:
        payload = {"detail": r.text[:500]}
    return JSONResponse(payload, status_code=r.status_code)
