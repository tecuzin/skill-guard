"""Run the pipeline without n8n: python -m pipeline.cli skills/<name>/skill.py"""

import argparse
import json
import sys
from pathlib import Path

from . import classify, launcher
from .models import CATEGORY_LABELS

RED, YELLOW, GREEN, BOLD, RESET = "\033[31m", "\033[33m", "\033[32m", "\033[1m", "\033[0m"


def _color(score: float, threshold: float) -> str:
    if score > threshold:
        return RED
    return YELLOW if score >= threshold / 2 else GREEN


def main() -> int:
    p = argparse.ArgumentParser(description="Analyse un skill, applique le seuil et décide de son lancement.")
    p.add_argument("path", type=Path, help="Fichier source du skill (skill.py)")
    p.add_argument("--threshold", type=float, help="Seuil de dangerosité (défaut : RISK_THRESHOLD)")
    p.add_argument("--no-slm", action="store_true", help="N'utiliser que l'analyse statique")
    p.add_argument("--json", action="store_true", help="Sortie JSON (aucune question posée)")
    p.add_argument("--approve", choices=["ask", "yes", "no"], default="ask",
                   help="Décision humaine si une alerte est levée (défaut : demander)")
    args = p.parse_args()

    code = args.path.read_text()
    name = args.path.parent.name if args.path.name == "skill.py" else args.path.stem
    analysis = classify.analyze(name, code, threshold=args.threshold, use_slm=False if args.no_slm else None)

    if args.json:
        print(json.dumps(analysis.model_dump(), ensure_ascii=False, indent=2))
        return 0 if analysis.verdict == "allowed" else 2

    t = analysis.threshold
    print(f"{BOLD}Skill :{RESET} {name}   {BOLD}Modèle :{RESET} {analysis.slm_model or 'désactivé'}   "
          f"{BOLD}Seuil :{RESET} {t:g}/10   ({analysis.duration_ms} ms)")
    if analysis.slm_error:
        print(f"{YELLOW}SLM indisponible, analyse statique seule : {analysis.slm_error}{RESET}")
    if not analysis.behaviors:
        print(f"{GREEN}Aucun comportement à risque détecté.{RESET}")
    for b in analysis.behaviors:
        c = _color(b.score, t)
        print(f"  {c}{b.score:>4.0f}/10{RESET}  {CATEGORY_LABELS[b.category]:<36} L{b.line or '?':<4} "
              f"[{'+'.join(b.sources)}] {b.description}")
        if b.evidence:
            print(f"          └ {b.evidence}")

    if analysis.verdict == "needs_review":
        print(f"\n{RED}{BOLD}ALERTE{RESET} : {len(analysis.flagged)} comportement(s) dépasse(nt) le seuil de {t:g}. "
              "Validation humaine requise.")
        decision = args.approve
        if decision == "ask":
            if not sys.stdin.isatty():
                print("Pas de terminal interactif : lancement refusé par défaut.")
                return 2
            decision = "yes" if input("Autoriser quand même ce skill ? [o/N] ").strip().lower() in ("o", "oui", "y", "yes") else "no"
        if decision != "yes":
            print(f"{RED}Skill bloqué.{RESET}")
            return 2
        print(f"{YELLOW}Approuvé manuellement.{RESET}")
    else:
        print(f"\n{GREEN}{BOLD}AUTORISÉ{RESET} : aucun comportement ne dépasse le seuil.")

    result = launcher.launch(name, code)
    print(f"\n{BOLD}Lancement{RESET} ({result['mode']}) : {result['command']}  → code {result['exit_code']}")
    if result["stdout"]:
        print(result["stdout"].rstrip())
    if result["stderr"]:
        print(f"{YELLOW}{result['stderr'].rstrip()}{RESET}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
