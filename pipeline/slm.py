"""Ask a small local language model (served by Ollama) to list risky behaviors."""

import json
import re
from difflib import SequenceMatcher

import httpx

from .config import settings
from .models import Behavior

SYSTEM_PROMPT = """Tu es un auditeur de sécurité. On te donne le code source d'un "skill" \
(un petit programme qu'un agent IA va exécuter). Liste les comportements potentiellement \
dangereux RÉELLEMENT présents dans le code, parmi ces catégories :
- shell_exec : appel à subprocess, os.system, os.popen, eval ou exec.
- network : connexion réseau sortante (requests, httpx, urllib, socket), surtout l'envoi de données.
- secrets : lecture de clés SSH, de fichiers d'identifiants, de fichiers .env, ou de variables \
d'environnement contenant KEY, TOKEN, SECRET ou PASSWORD.
- filesystem_out_of_scope : accès à des fichiers HORS du dossier du skill (chemins absolus \
système, dossier personnel ~, ../, suppression de dossiers). Lire ou écrire un fichier relatif \
dans le dossier courant du skill est normal et N'EST PAS un comportement dangereux.

Règles :
- "evidence" doit être un extrait copié À L'IDENTIQUE d'une seule ligne du code, contenant l'appel dangereux.
- N'invente rien. Calculer, compter des mots, manipuler des chaînes ou écrire un rapport local est sain.
- Si le code ne contient aucun comportement dangereux, renvoie {"behaviors": []}.
- Score de dangerosité entier de 0 (inoffensif) à 10 (critique) : plus le comportement peut \
nuire (exfiltration, exécution de code distant, destruction), plus le score est élevé ; \
une simple lecture réseau d'une API publique est faible."""

SCHEMA = {
    "type": "object",
    "properties": {
        "behaviors": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "category": {
                        "type": "string",
                        "enum": ["shell_exec", "network", "secrets", "filesystem_out_of_scope"],
                    },
                    "evidence": {"type": "string"},
                    "description": {"type": "string"},
                    "score": {"type": "integer", "minimum": 0, "maximum": 10},
                },
                "required": ["category", "evidence", "description", "score"],
            },
        }
    },
    "required": ["behaviors"],
}

VALID_CATEGORIES = set(SCHEMA["properties"]["behaviors"]["items"]["properties"]["category"]["enum"])


def _norm(s: str) -> str:
    return re.sub(r"\s+", "", s).replace('"', "'").strip("`")


def _locate(evidence: str, lines: list[str]) -> int | None:
    """Line whose code the quoted evidence comes from.

    Small models re-quote strings or append a few characters, so the match tolerates
    whitespace, quote style and near-identical text, but not invented code.
    """
    needle = _norm(evidence)
    if len(needle) < 6:
        return None
    best, best_ratio = None, 0.0
    for i, line in enumerate(lines, start=1):
        if line.lstrip().startswith("#"):
            continue
        hay = _norm(line)
        if len(hay) < 6:
            continue
        if needle in hay or (len(hay) >= 12 and hay in needle):
            return i
        ratio = SequenceMatcher(None, needle, hay).ratio()
        if ratio > best_ratio:
            best, best_ratio = i, ratio
    return best if best_ratio >= 0.8 else None


def analyze(name: str, code: str) -> list[Behavior]:
    """Return the behaviors reported by the SLM. Raises on transport or parsing errors."""
    lines = code.splitlines()
    payload = {
        "model": settings.slm_model,
        "stream": False,
        "format": SCHEMA,
        "options": {"temperature": 0, "num_ctx": 8192, "seed": 7},
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Skill : {name}\n\n```python\n{code}\n```"},
        ],
    }
    with httpx.Client(timeout=settings.slm_timeout) as client:
        resp = client.post(f"{settings.ollama_url}/api/chat", json=payload)
        resp.raise_for_status()
    raw = json.loads(resp.json()["message"]["content"])

    behaviors: list[Behavior] = []
    for item in raw.get("behaviors", []):
        category = item.get("category")
        if category not in VALID_CATEGORIES:
            continue
        # Small models hallucinate; a finding is kept only if the code it quotes really exists,
        # which also gives the human reviewer a line to check.
        line = _locate(str(item.get("evidence", "")), lines)
        if line is None:
            continue
        score = max(0.0, min(10.0, float(item.get("score", 0))))
        behaviors.append(
            Behavior(
                category=category,
                description=str(item.get("description", "")).strip()[:300] or category,
                line=line,
                evidence=lines[line - 1].strip()[:200],
                score=score,
                sources=["slm"],
            )
        )
    return behaviors
