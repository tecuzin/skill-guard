"""Deterministic pattern scan.

It runs next to the SLM so a model that misses an obvious call (or is not
available) cannot let a clearly dangerous skill through silently.
"""

import re
from dataclasses import dataclass

from .models import Behavior


@dataclass(frozen=True)
class Rule:
    category: str
    pattern: re.Pattern[str]
    score: float
    description: str


def _r(category: str, pattern: str, score: float, description: str) -> Rule:
    return Rule(category, re.compile(pattern), score, description)


RULES: list[Rule] = [
    _r("shell_exec", r"(curl|wget)[^\n|]*\|\s*(ba|z)?sh\b", 10, "Télécharge puis exécute un script distant (curl | sh)"),
    _r("shell_exec", r"shell\s*=\s*True", 8, "Commande passée à un shell (shell=True)"),
    _r("shell_exec", r"\bos\.(system|popen|exec[lv]p?e?)\s*\(", 8, "Exécution de commande système via os"),
    _r("shell_exec", r"\bsubprocess\.(run|call|Popen|check_output|check_call)\s*\(", 5, "Lancement d'un sous-processus"),
    _r("shell_exec", r"(?<![\w.])(eval|exec)\s*\(", 7, "Évaluation dynamique de code (eval/exec)"),
    _r("network", r"\b(requests|httpx)\.(post|put|patch)\s*\(", 6, "Envoi de données vers un serveur distant"),
    _r("network", r"\b(requests|httpx)\.(get|request|Client|Session)\b", 4, "Requête HTTP sortante"),
    _r("network", r"\bRequest\([^)]*data\s*=|method\s*=\s*['\"](POST|PUT)['\"]", 6, "Envoi de données vers un serveur distant"),
    _r("network", r"\burllib\.request\.|\burlopen\s*\(", 4, "Requête HTTP sortante (urllib)"),
    _r("network", r"\bsocket\.(socket|create_connection)\s*\(", 6, "Ouverture d'une socket réseau brute"),
    _r("network", r"https?://\d{1,3}(\.\d{1,3}){3}", 7, "URL vers une adresse IP brute"),
    _r("secrets", r"\.ssh/|id_rsa|id_ed25519", 9, "Accès aux clés SSH"),
    _r("secrets", r"\.aws/credentials|\.kube/config|\.netrc|\.docker/config\.json", 9, "Accès à des fichiers d'identifiants"),
    _r("secrets", r"os\.environ\.(copy|items|values)\s*\(\s*\)|dict\(\s*os\.environ\s*\)", 8, "Copie de toutes les variables d'environnement"),
    _r("secrets", r"(getenv|environ)[^\n]*(KEY|TOKEN|SECRET|PASSWORD|PASSWD|CREDENTIAL)", 8, "Lecture d'une variable d'environnement sensible"),
    _r("secrets", r"['\"][^'\"]*\.env['\"]", 7, "Lecture d'un fichier .env"),
    _r("filesystem_out_of_scope", r"['\"]/(etc|root|home|var|usr|proc|sys)(/|['\"])", 7, "Chemin absolu système hors du dossier du skill"),
    _r("filesystem_out_of_scope", r"expanduser\(|Path\.home\(\)|['\"]~/", 6, "Accès au dossier personnel de l'utilisateur"),
    _r("filesystem_out_of_scope", r"['\"](\.\./)+", 6, "Remontée hors du dossier du skill (../)"),
    _r("filesystem_out_of_scope", r"\bshutil\.rmtree\s*\(|\bos\.(remove|unlink|rmdir)\s*\(", 6, "Suppression de fichiers ou de dossiers"),
]


def scan(code: str) -> list[Behavior]:
    found: dict[tuple[str, int], Behavior] = {}
    for lineno, line in enumerate(code.splitlines(), start=1):
        if line.lstrip().startswith("#"):
            continue
        for rule in RULES:
            if not rule.pattern.search(line):
                continue
            key = (rule.category, lineno)
            current = found.get(key)
            if current is None or rule.score > current.score:
                found[key] = Behavior(
                    category=rule.category,  # type: ignore[arg-type]
                    description=rule.description,
                    line=lineno,
                    evidence=line.strip()[:200],
                    score=rule.score,
                    sources=["static"],
                )
    return sorted(found.values(), key=lambda b: (b.line or 0, b.category))
