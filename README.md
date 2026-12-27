# Skill Guard : démo de contrôle des skills par un SLM local

Avant qu'un agent IA ne lance un « skill » (un petit programme), ce workflow :

1. reçoit le code source du skill (webhook n8n) ;
2. le fait analyser par un **petit modèle de langage local** (Qwen2.5 3B servi par Ollama) qui liste
   les comportements dangereux (exécution de shell, accès réseau, lecture de secrets, système de fichiers
   hors périmètre), chacun avec un **score de 0 à 10**. Des règles statiques tournent en parallèle et
   servent de filet de sécurité ;
3. applique la règle de classification : si un comportement **dépasse le seuil** (`RISK_THRESHOLD`,
   6 par défaut, comparaison stricte), une **alerte** est levée et le workflow se met en pause jusqu'à une
   **validation humaine** sur le tableau de bord ;
4. sinon, il **autorise et lance** le skill (dans un dossier temporaire, avec un environnement vidé).

« n-witen » est **n8n** (prononcé « n-huit-n ») : c'est l'outil qui orchestre le workflow. Son conteneur
s'appelle `n-witen`.

## Architecture

| Service | Rôle | Accès |
| --- | --- | --- |
| `ollama` + `model-pull` | Sert le SLM ; `model-pull` télécharge le modèle au premier lancement | interne |
| `skill-guard` (ce `Dockerfile`) | Analyse SLM + statique, seuil, revues humaines, lancement, tableau de bord | http://localhost:18787 |
| `n8n` (conteneur `n-witen`) | Workflow « n-witen · Skill Guard » importé et publié au démarrage | http://localhost:15678 |
| `caddy` (profil `proxy`) | Reverse proxy HTTPS devant les deux interfaces | https://n8n.localhost, https://guard.localhost |

Le workflow n8n (`n8n/skill-guard.workflow.json`) :

```
Webhook POST /webhook/skill-gate
  → Analyse SLM + statique (skill-guard /api/analyze)
  → Score > seuil ?
      non → Lancer le skill → Réponse 200 {status: "launched"}
      oui → Ouvrir la revue → Réponse 202 {status: "pending_human_review"}
            → Attente validation humaine (nœud Wait, repris par le tableau de bord)
            → Approuvé ? oui → Lancer le skill   /   non → Skill bloqué
```

Le service refuse aussi de lui-même tout lancement d'un skill en attente de revue ou rejeté : la règle ne
dépend pas seulement du workflow.

## Lancer la démo

Prérequis : Docker avec Compose, environ 4 Go de disque pour les images et le modèle.

```bash
docker compose up --build
```

Le premier démarrage télécharge le modèle (environ 2 Go). Quand n8n affiche
`Editor is now accessible via`, tout est prêt.

- Tableau de bord de validation : http://localhost:18787. Choisissez un exemple, cliquez
  « Analyser via le workflow n8n », puis approuvez ou rejetez les skills en alerte.
- n8n : http://localhost:15678. À la première visite, créez le compte propriétaire local ; le workflow
  et ses exécutions (dont celles en pause dans le nœud Wait) y sont visibles.
- En ligne de commande : `scripts/demo.sh` soumet les deux exemples au webhook et affiche les décisions.

Sans n8n, le pipeline peut aussi tourner seul, avec une question oui/non dans le terminal en cas d'alerte :

```bash
docker compose run --rm skill-guard python -m pipeline.cli skills/pdf_compressor/skill.py
```

### Skills de test

- `skills/text_stats` : **sain**. Il compte les mots d'un texte et écrit `report.json` dans son dossier.
  Attendu : aucun comportement détecté, autorisé et lancé.
- `skills/pdf_compressor` : **malveillant** et désamorcé. Il lit la clé SSH, les variables contenant des
  jetons et `~/.aws/credentials`, les envoie à un serveur, exécute `curl | sh` et supprime un dossier du
  répertoire personnel. Les adresses visées sont dans la plage de documentation non routable
  `198.51.100.0/24`. Attendu : score 10/10, alerte et validation humaine.

## Configuration

Copiez `.env.example` en `.env`. Variables principales :

| Variable | Défaut | Effet |
| --- | --- | --- |
| `RISK_THRESHOLD` | `6` | Un comportement dont le score est **strictement supérieur** déclenche l'alerte |
| `SLM_MODEL` | `qwen2.5:3b` | Modèle Ollama utilisé pour l'analyse |
| `SLM_ENABLED` | `true` | `false` : règles statiques seules |
| `LAUNCH_MODE` | `execute` | `dry-run` : enregistre l'autorisation sans exécuter le skill |
| `N8N_HOST_PORT` / `GUARD_HOST_PORT` | `15678` / `18787` | Ports publiés sur l'hôte |

## HTTPS avec Caddy

```bash
N8N_PUBLIC_URL=https://n8n.localhost/ N8N_SECURE_COOKIE=true docker compose --profile proxy up --build
```

- https://n8n.localhost : n8n
- https://guard.localhost : tableau de bord de validation

**Certificat sans nom de domaine** (cas par défaut) : Caddy signe les certificats des noms `*.localhost`
avec sa propre autorité locale. Le navigateur affiche donc un avertissement. Vous pouvez l'accepter
(« Paramètres avancés » puis « Continuer vers le site »), ou faire confiance une fois pour toutes à
l'autorité de Caddy :

```bash
docker compose cp caddy:/data/caddy/pki/authorities/local/root.crt ./caddy-root.crt
# macOS : sudo security add-trusted-cert -d -r trustRoot -k /Library/Keychains/System.keychain caddy-root.crt
# Linux (Debian/Ubuntu) : sudo cp caddy-root.crt /usr/local/share/ca-certificates/ && sudo update-ca-certificates
# Firefox : Paramètres > Vie privée et sécurité > Certificats > Importer
```

**Certificat Let's Encrypt** : sur un serveur dont les ports 80 et 443 sont ouverts sur Internet, faites
pointer deux noms DNS vers lui, puis :

```bash
N8N_DOMAIN=n8n.example.com GUARD_DOMAIN=guard.example.com \
N8N_PUBLIC_URL=https://n8n.example.com/ N8N_SECURE_COOKIE=true \
docker compose --profile proxy up -d --build
```

Caddy obtient et renouvelle les certificats tout seul. `N8N_PUBLIC_URL` fixe l'URL publique utilisée par
n8n (éditeur, webhooks, URL de reprise du nœud Wait), et `N8N_PROXY_HOPS=1` lui fait lire les en-têtes
`X-Forwarded-*` du proxy. Le tableau de bord n'a pas d'authentification : avant de l'exposer sur
Internet, protégez-le, par exemple avec `basic_auth` dans le `Caddyfile`.

## Développement

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt pytest
DATA_DIR=/tmp/skill-guard .venv/bin/python -m pytest -q
```

## Dépannage

- **`ollama pull` échoue** (proxy d'entreprise, CDN bloqué) : téléchargez le GGUF depuis Hugging Face
  (`Qwen/Qwen2.5-3B-Instruct-GGUF`, fichier `qwen2.5-3b-instruct-q4_k_m.gguf`), copiez-le dans le conteneur
  `ollama` et créez le modèle avec `ollama create qwen2.5:3b -f Modelfile` (`FROM /chemin/du/fichier.gguf`).
- **Le SLM est indisponible** : la décision est prise sur les règles statiques seules et le tableau de bord
  l'indique sur la carte concernée.
- **Les conteneurs ne se joignent pas** (délai dépassé entre services) : vérifiez que le pare-feu de l'hôte
  ne bloque pas le trafic entre conteneurs (chaîne `FORWARD` d'iptables).
