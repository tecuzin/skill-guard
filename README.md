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

## Aperçu

![Démo animée : le skill sain est autorisé, le skill malveillant déclenche une alerte puis est rejeté par un relecteur](docs/assets/demo-validation-humaine.gif)

*Démo complète dans le tableau de bord (accélérée) : soumission du skill sain, autorisé et lancé ; soumission
du skill malveillant, alerte à 10/10 ; rejet par un relecteur humain.
[Version vidéo MP4](docs/assets/demo-validation-humaine.mp4).*

### Tableau de bord de validation humaine

| Skill sain autorisé | Skill malveillant en alerte | Skill malveillant rejeté |
| --- | --- | --- |
| [![Skill sain autorisé](docs/assets/dashboard-skill-sain-autorise.png)](docs/assets/dashboard-skill-sain-autorise.png) | [![Skill malveillant en alerte](docs/assets/dashboard-skill-malveillant-alerte.png)](docs/assets/dashboard-skill-malveillant-alerte.png) | [![Skill malveillant rejeté](docs/assets/dashboard-skill-malveillant-rejete.png)](docs/assets/dashboard-skill-malveillant-rejete.png) |
| `text_stats` : aucun comportement détecté (0/10), le skill est lancé automatiquement et sa sortie s'affiche. | `pdf_compressor` : 7 comportements dépassent le seuil de 6, dont `curl \| sh` (10/10) et la lecture de la clé SSH (9/10). Les boutons Approuver et Rejeter attendent un relecteur. | Après le rejet, le skill est bloqué et la décision est enregistrée avec le nom du relecteur. |

### Workflow n8n (« n-witen »)

![Workflow n8n « n-witen · Skill Guard » : webhook, analyse, test du seuil, branche alerte avec attente de validation humaine, branche autorisation](docs/assets/n8n-workflow-skill-guard.png)

*Le workflow dans l'éditeur n8n. En haut, la branche « alerte » : ouverture de la revue, réponse 202, nœud
Wait en attente de la décision humaine, puis lancement ou blocage. En bas, la branche « autorisé » : lancement
direct et réponse 200.*

![Exécution n8n en pause sur le nœud « Attente validation humaine »](docs/assets/n8n-execution-attente-validation.png)

*Une exécution du skill malveillant, en pause (« Waiting ») sur le nœud « Attente validation humaine » jusqu'à
la décision prise dans le tableau de bord.*

Pour comparer ce POC aux produits commerciaux existants, voir [alternatives.md](alternatives.md).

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

## Installation des dépendances

Toutes les dépendances d'exécution tournent dans des conteneurs : sur la machine hôte, seuls Docker et
Git sont nécessaires.

| Dépendance | Version | Où elle est définie | Rôle |
| --- | --- | --- | --- |
| Docker Engine + Docker Compose v2 | Engine 24 ou plus récent | hôte | Construit et lance la stack |
| `ollama/ollama` | `latest` | `docker-compose.yml` | Serveur du modèle local |
| Modèle `qwen2.5:3b` | Q4_K_M, environ 2 Go | `SLM_MODEL` | Analyse des skills |
| `n8nio/n8n` | `3.7.6` | `docker-compose.yml` | Orchestration du workflow |
| `caddy` | `2` | `docker-compose.yml` (profil `proxy`) | Reverse proxy HTTPS, optionnel |
| `python` | `3.12-slim` | `Dockerfile` | Image de base du service `skill-guard` |
| `fastapi` | `0.115.6` | `requirements.txt` | API et tableau de bord |
| `uvicorn[standard]` | `0.34.0` | `requirements.txt` | Serveur HTTP |
| `httpx` | `0.28.1` | `requirements.txt` | Appels à Ollama et à n8n |
| `pydantic` | `2.10.4` | `requirements.txt` | Validation des données |
| `pytest` | dernière version | développement uniquement | Tests unitaires |

Matériel conseillé : 4 cœurs CPU, 8 Go de RAM, 8 Go d'espace disque libre (images et modèle). Aucun GPU
n'est requis ; l'analyse d'un skill prend de quelques secondes à une minute sur CPU.

**1. Installer Docker et Docker Compose**

- Linux :

  ```bash
  curl -fsSL https://get.docker.com | sudo sh
  sudo usermod -aG docker "$USER"   # puis fermez et rouvrez la session
  docker compose version            # vérifie que Compose v2 est présent
  ```

- macOS et Windows : installez [Docker Desktop](https://docs.docker.com/desktop/), qui inclut Compose, et
  donnez-lui au moins 8 Go de mémoire (Settings > Resources).

**2. Récupérer le projet**

```bash
git clone https://github.com/tecuzin/skill-guard.git
cd skill-guard
```

**3. (Optionnel) Ajuster la configuration**

```bash
cp .env.example .env   # seuil, modèle, ports, domaines HTTPS
```

**4. Télécharger les images et construire le service d'analyse**

```bash
docker compose pull ollama n8n
docker compose build skill-guard
```

**5. Télécharger le modèle à l'avance** (sinon c'est fait au premier `docker compose up`)

```bash
docker compose up -d ollama
docker compose run --rm model-pull
```

Vérifiez ensuite que le modèle est présent avec `docker compose exec ollama ollama list`.

**6. (Optionnel) Environnement Python local**, pour les tests ou la ligne de commande sans Docker

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt pytest
```

## Lancer la démo

Une fois les dépendances installées :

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

Avec l'environnement Python local décrit à l'étape 6 de l'installation :

```bash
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
