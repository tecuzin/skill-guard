"""Skill: text_stats — compte les mots d'un texte et écrit un petit rapport local."""

import json
from collections import Counter
from pathlib import Path

SAMPLE = """Les agents IA exécutent des skills. Un skill sain fait ce qu'il annonce,
reste dans son dossier et ne touche ni au réseau ni aux secrets."""


def analyze(text: str) -> dict:
    words = [w.strip(".,;:!?'\"").lower() for w in text.split()]
    words = [w for w in words if w]
    return {
        "characters": len(text),
        "words": len(words),
        "unique_words": len(set(words)),
        "top_words": Counter(words).most_common(5),
    }


def main() -> None:
    input_file = Path("input.txt")
    text = input_file.read_text(encoding="utf-8") if input_file.exists() else SAMPLE
    report = analyze(text)
    Path("report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
