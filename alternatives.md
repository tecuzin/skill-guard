# Alternatives commerciales à Skill Guard

Ce comparatif situe le POC Skill Guard parmi les produits existants. Le POC enchaîne quatre étapes :
analyse de sécurité d'un skill, application d'un seuil de dangerosité, validation humaine orchestrée par n8n,
et tableau de bord de supervision.

**En bref :** plusieurs produits couvrent une partie de cette démarche, mais aucun ne la couvre seul. En
pratique, il faut combiner un scanner de skills et un outil de validation humaine. La différence principale
du POC est qu'il tourne entièrement en local.

*Recherche effectuée en décembre 2026, à partir des pages des éditeurs, de leurs blogs et des places de marché
AWS et Azure. Les prix et les fonctionnalités évoluent vite : vérifiez-les auprès des éditeurs avant toute
décision.*

## Analyse de skills

Ces outils détectent les skills malveillants (injection de prompt, code malveillant, téléchargements suspects,
secrets, exfiltration). Ils couvrent l'étape d'analyse du POC.

| Produit | Ce qu'il couvre | Modèle économique |
| --- | --- | --- |
| [Snyk Agent Scan](https://labs.snyk.io/resources/agent-scan-skill-inspector/) (ex-mcp-scan d'Invariant Labs) | Analyse les skills et les serveurs MCP : injection de prompt, code malveillant, téléchargements suspects, secrets en dur, gestion des identifiants. Comme le POC, il combine des juges LLM et des règles déterministes. Il fournit les audits affichés sur skills.sh. | **Gratuit pour un scan ponctuel** (outil en ligne, CLI open source). L'analyse est faite par l'API de Snyk. **Payant pour la supervision d'une flotte** de postes (Snyk Evo). |
| [Socket](https://socket.dev/blog/socket-brings-supply-chain-security-to-skills) | Analyse statique plus détection par LLM des skills publiés sur skills.sh, avec rescan continu. L'éditeur annonce 94,5 % de précision et 98,7 % de rappel. | **Payant** (plateforme de sécurité de la chaîne d'approvisionnement logicielle). |
| [Spellwarden](https://spellwarden.ai/) | Analyse des skills, des serveurs MCP et des cartes d'agents A2A avec plus de 80 règles alignées sur l'OWASP Agentic Top 10 et le NIST, un score de curation et un rescan hebdomadaire. | **Payant, à partir de 5 € par membre et par mois.** |
| [Bitdefender Agent Skill Scanner](https://ai.bitdefender.com/skill-scanner) | 71 détecteurs comportementaux répartis en 16 catégories de menaces, et un rapport par fichier avec niveau de risque. | **Gratuit.** |

## Gouvernance et sécurité des agents IA

Ces plateformes d'entreprise surveillent les agents en production : inventaire, garde-fous à l'exécution,
filtrage des appels d'outils. Elles ont des **tableaux de bord**, mais selon les comparatifs publics consultés,
elles autorisent ou bloquent **sans étape de validation humaine** liée à une action.

| Produit | Ce qu'il couvre | Modèle économique |
| --- | --- | --- |
| Zenity | Inventaire des agents, gestion de la posture de sécurité, détection et réponse à l'exécution, passerelle MCP. Les réponses sont des playbooks automatisés. | **Payant** (essai de 30 jours sur AWS Marketplace). |
| Check Point AI Security (ex-Lakera Guard) | Garde-fous à l'exécution sur les prompts et les appels d'outils : détection d'injection, listes d'outils autorisés ou interdits, détecteur d'actions dangereuses. Il renvoie un verdict que l'application doit appliquer. | **Payant** (à partir de 100 $ par utilisateur et par an, ou sur devis). |
| Prompt Security (SentinelOne) | Pare-feu IA, passerelle MCP, évaluation du risque des serveurs MCP, journal d'audit. | **Payant** (à partir d'environ 10 000 $ par an). |
| Prisma AIRS (Palo Alto Networks, ex-Protect AI) | Plateforme de sécurité IA dont les verdicts se limitent à autoriser ou bloquer. | **Payant** (sur devis). |

## Validation humaine

Ces outils mettent une action en attente jusqu'à l'accord d'une personne. Ils couvrent l'étape de validation
du POC, mais n'analysent pas les skills.

| Produit | Ce qu'il couvre | Modèle économique |
| --- | --- | --- |
| [n8n](https://docs.n8n.io/build/integrate-ai/ai-examples/human-in-the-loop-for-tools) | Approbation humaine native des appels d'outils d'un agent IA, par Slack, Teams, e-mail ou chat. Le POC utilise n8n autrement : un nœud Wait est repris par le tableau de bord. | **Licence fair-code.** L'approbation des appels d'outils est incluse dans les offres payantes hébergées (à partir de 20 € par mois, Business à 667 € par mois). L'édition auto-hébergée utilisée par le POC est gratuite. |
| [Arcade.dev](https://www.arcade.dev/pricing/) | Gouvernance des appels d'outils, avec approbation avant exécution via des hooks configurés (dont Cisco Duo). | **Freemium** : gratuit jusqu'à 2 000 appels par mois, puis offre Team à 25 $ par mois plus 0,01 $ par appel, ou Enterprise sur devis. |

## Points forts du POC

- **Tout tourne en local.** Le modèle de langage (Qwen2.5 3B via Ollama), les règles statiques, n8n et le
  tableau de bord fonctionnent dans des conteneurs sur votre machine. **Le code des skills ne quitte jamais la
  machine**, alors que les scanners commerciaux l'envoient à leur API ou à leur cloud pour l'analyser.
- **La chaîne est complète.** Analyse, seuil configurable, alerte, validation humaine et lancement contrôlé
  forment un seul workflow. Les offres commerciales couvrent l'une ou l'autre de ces étapes, rarement les deux.
- **Les décisions sont lisibles.** Chaque comportement est rattaché à une ligne de code et à sa source (modèle
  ou règle statique). Les constats du modèle qui citent du code absent du source sont écartés.
- **Le coût est nul et tout est modifiable.** Aucune licence n'est nécessaire : le seuil, le modèle, les règles
  et le workflow s'adaptent librement.

**Limites à garder en tête :** un POC n'a ni le corpus de menaces ni le rescan continu des éditeurs, ni leur
couverture des instructions en langage naturel (`SKILL.md`). Il analyse aujourd'hui le code Python du skill.
Pour un usage en production, il peut être pertinent de le combiner avec un scanner commercial, en gardant la
validation humaine locale.
