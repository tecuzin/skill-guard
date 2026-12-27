import time

from . import slm, static_scan
from .config import settings
from .models import Analysis, Behavior


def merge(static: list[Behavior], model: list[Behavior]) -> list[Behavior]:
    """Fuse findings that point at the same category and line; keep the highest score."""
    merged: dict[tuple[str, int | None], Behavior] = {}
    for b in [*static, *model]:
        key = (b.category, b.line)
        prev = merged.get(key)
        if prev is None:
            merged[key] = b
            continue
        best = b if b.score > prev.score else prev
        merged[key] = best.model_copy(
            update={"sources": sorted(set(prev.sources) | set(b.sources))}
        )
    return sorted(merged.values(), key=lambda b: (-b.score, b.line or 0))


def classify(behaviors: list[Behavior], threshold: float) -> tuple[str, list[Behavior]]:
    flagged = [b for b in behaviors if b.score > threshold]
    return ("needs_review" if flagged else "allowed"), flagged


def analyze(name: str, code: str, threshold: float | None = None, use_slm: bool | None = None) -> Analysis:
    started = time.monotonic()
    threshold = settings.risk_threshold if threshold is None else threshold
    use_slm = settings.slm_enabled if use_slm is None else use_slm

    static = static_scan.scan(code)
    model: list[Behavior] = []
    slm_error = None
    if use_slm:
        try:
            model = slm.analyze(name, code)
        except Exception as exc:  # the static scan still guards the decision
            slm_error = f"{type(exc).__name__}: {exc}"[:300]

    behaviors = merge(static, model)
    verdict, flagged = classify(behaviors, threshold)
    return Analysis(
        behaviors=behaviors,
        max_score=max((b.score for b in behaviors), default=0.0),
        threshold=threshold,
        verdict=verdict,  # type: ignore[arg-type]
        flagged=flagged,
        slm_model=settings.slm_model if use_slm else None,
        slm_error=slm_error,
        duration_ms=int((time.monotonic() - started) * 1000),
    )
