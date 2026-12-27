"""Helper for demo.sh: builds the webhook payload, or pretty-prints the workflow's answer."""

import json
import sys

if len(sys.argv) == 4 and sys.argv[1] == "--payload":
    with open(sys.argv[3], encoding="utf-8") as f:
        print(json.dumps({"name": sys.argv[2], "code": f.read()}))
    sys.exit(0)

r = json.load(sys.stdin)
if "status" not in r:
    print(json.dumps(r, ensure_ascii=False, indent=2))
    sys.exit(1)
print(f"statut : {r['status']}   score max : {r['max_score']}/10   seuil : > {r['threshold']}")
for b in r["behaviors"]:
    print(f"  {b['score']:>4}/10  {b['category']:<24} L{b['line']:<4} [{'+'.join(b['sources'])}] {b['description']}")
if r["status"] == "pending_human_review":
    print("  -> alerte levée : décision humaine attendue sur le tableau de bord (port 18787)")
elif r.get("launch"):
    print(f"  -> autorisé et lancé, code de sortie {r['launch']['exit_code']}")
