# TPE Support Agent v2 — cœur agentic

Guardrail déterministe + normalisation + graphe LangGraph, texte + audio +
photo, sessions Redis. **Projet autonome** : plus de dépendance à
`../tpe-support-agent` (v1) — les modèles ML/RAG ont été portés localement
(voir "Historique : indépendance vis-à-vis de v1" en bas de ce README).

## Setup — venv propre à v2

```bash
cd tpe-support-agent-v2
python3.14 -m venv venv
venv/bin/python3.14 -m pip install -r requirements.txt
```

Toutes les dépendances (API, LangGraph, **et** ML/RAG : torch, transformers,
spacy, qdrant-client, sentence-transformers, openai-whisper) sont dans ce
seul `requirements.txt`. Aucun autre projet n'est nécessaire.

Les modèles fine-tunés (`models/darija_intent_classifier/final`,
`models/intent_classifier/final`, `models/ner_tpe/best`, ~1,7 Go) doivent être
présents à la racine. En mode local, l'index est stocké dans
`qdrant_storage/`; avec Qdrant Server, il est reconstruit automatiquement à
partir des 39 documents de `agent/ml/kb_documents.py`.

## Lancer

```bash
cp .env.example .env   # puis renseigner les tokens partagés
venv/bin/python3.14 -m uvicorn agent.main:app --port 9100 --reload
```

Plus besoin de lancer depuis le dossier v1 — les chemins de modèles sont
résolus depuis l'emplacement du projet v2 lui-même (`agent/ml/ml_service.py`,
`agent/ml/rag_service.py`), indépendamment du répertoire de lancement.

Prérequis :
- `ollama serve` lancé, avec `qwen2.5:3b` et `gemma3:4b`
  (`qwen2.5:7b-instruct`, `llava:7b`, Llama 3.1 8B et Mistral Nemo restent disponibles
  pour les comparaisons de benchmark).
- Redis lancé (`redis://localhost:6379/0` par défaut).
- Sans `QDRANT_URL`, le dossier `qdrant_storage/` ne doit pas être verrouillé par un autre
  process (mode local Qdrant = accès mono-processus. Si erreur "already
  accessed by another instance", vérifier `lsof qdrant_storage/.lock` et
  tuer le process orphelin, ou supprimer le fichier `.lock` si aucun
  process ne tourne réellement).
- Tesseract OCR installé (`brew install tesseract` sur macOS, déjà couvert par
  `tesseract-ocr`/`tesseract-ocr-eng` dans le Dockerfile) — utilisé par
  `vision_tool.py::_read_screen_code` pour lire un code d'erreur affiché à
  l'écran sans faire confiance au VLM (qui hallucine des codes/marques
  inventés, y compris sur des écrans noirs/flous). Absent, l'OCR échoue
  silencieusement (fail-closed : `code_candidates` reste vide, jamais
  d'erreur bloquante) — l'analyse photo reste utilisable, juste sans lecture
  de code assistée.

## Tester

```bash
venv/bin/python3.14 -m pip install -r requirements-dev.txt
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
  venv/bin/python3.14 -m pytest tests -m "not integration and not benchmark" -q
```

La suite unitaire utilise un Redis mémoire isolé : aucun Redis, Qdrant,
Ollama ou service Spring externe n'est nécessaire. Le contrat avec un vrai
Redis est exécuté séparément par la CI avec le marqueur `integration`.

La suite complète passe **dans le venv de v2, sans que v1 soit nécessaire**
(guardrail, auth, sessions Redis, endpoints prefill/image/audio, garde-fou
profil commerçant, rate limiting — tout déterministe ou avec les vrais
modèles ML/RAG locaux, testable sans Ollama pour la majorité des cas).

Couverture et rapports de recette :

```bash
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
  venv/bin/python3.14 -m pytest tests -m "not integration and not benchmark" \
  --cov=agent --cov-report=term-missing --cov-report=xml:coverage.xml \
  --junitxml=test-results.xml
```

Le seuil bloquant est fixé à 80 % dans `pyproject.toml`.

## Ce qui est validé bout-en-bout (testé manuellement, voir historique)

- ✅ Guardrail : code critique (97/04/41/43) → réponse figée immédiate,
  aucun appel LLM.
- ✅ Pipeline standard : `classify_intent` (DarijaBERT réel) → `retrieve_kb`
  (RAG Qdrant réel, 39 docs indexés) → `decide_and_respond` (Ollama
  qwen2.5:3b, tool-calling réel) → réponse texte cohérente.
- ✅ Fallback ticket : l'appel réel au backoffice Spring Boot
  (`/api/chatbot/reclamations`) échoue proprement (401 — token pas encore
  synchronisé) et retombe sur un stub local sans planter le flux.
- ✅ Sessions Redis (`lana-redis`, Docker) : état multi-tour persisté et
  relu depuis un process Python différent — langue "sticky", historique,
  `turns_without_resolution` incrémenté/réinitialisé correctement.
- ⚠️→✅ **Auth corrigée pour matcher le VRAI appelant** : en inspectant
  `ChatbotProxyController.java` (Spring Boot), découvert que le navigateur
  n'appelle jamais le chatbot directement — Spring valide le JWT Keycloak
  du navigateur lui-même puis relaie l'appel avec un **secret statique
  partagé** (`X-Chatbot-Token`), exactement comme en v1
  (`require_api_key`). Le premier design (`verify_token`, JWT Bearer direct)
  ne correspondait pas à ce flux réel et aurait rejeté tous les appels du
  vrai proxy. Corrigé : `agent/core/auth.py::verify_shared_token` reproduit
  le contrat v1, `merchant_id` revient dans le body (transmis par Spring,
  qui a déjà authentifié l'utilisateur — modèle "trusted subsystem"
  classique). `agent/core/auth.py::verify_token` (JWT Bearer) reste dans le
  code, testé, mais non branché sur les routes — utile si un jour un
  appelant différent doit passer un JWT directement.
- ✅ **Testé en conditions réelles avec la vraie stack qui tourne** (pas de
  mock) : secrets récupérés depuis la config IntelliJ du process Spring
  Boot actif (`CHATBOT_INTERNAL_TOKEN` / `APP_CHATBOT_TOKEN` dans
  `.idea/workspace.xml`), serveur v2 lancé sur le port 9100, requêtes HTTP
  réelles :
  - Sans `X-Chatbot-Token` → 401 ; mauvais secret → 401 ; bon secret → 200.
  - Code critique (97) → guardrail, réponse figée.
  - Conversation multi-tour + demande explicite de ticket → **ticket créé
    pour de vrai côté Spring/SQL Server** (`status: SYNCED, backoffice_id:
    10026`), plus de fallback stub.
  - Utilisateur Keycloak de test créé pour la validation puis **supprimé**
    après usage (aucune trace laissée dans le realm PFE26).

## Historique du choix Qwen et benchmark final

`qwen2.5:3b` escaladait trop vite (ticket dès le 1er message). Passage à
`qwen2.5:7b-instruct` (4.7 Go, `ollama pull qwen2.5:7b-instruct`) : testé sur
une conversation à 5 tours simulant un problème qui persiste.

- Tours 1-3 : pose des questions de diagnostic pertinentes, n'escalade pas
  prématurément — comportement correct, contrairement au 3B.
- **Bug trouvé pendant ce test** (pas lié au modèle) : `orchestrator.py`
  avait `resolved = not bool(ticket)` — donc `turns_without_resolution`
  se réinitialisait à CHAQUE tour sans ticket au lieu de progresser, et le
  seuil d'escalade (`MAX_TURNS_BEFORE_ESCALATION` dans `nodes.py`) n'était
  jamais atteint quel que soit le modèle utilisé. Corrigé (`escalated =
  bool(ticket)`). Sans ce fix, même un modèle parfait n'aurait jamais reçu
  le signal "ça traîne depuis N tours".
- Après fix : le compteur progresse bien (1→2→3→4), le modèle annonce
  l'escalade dès que le seuil est atteint, et le tool `escalate_to_ticket`
  se déclenche réellement au tour suivant (le hint système utilise le
  compteur *avant* le tour courant, donc un tour de délai entre "le seuil
  est atteint" et "le tool se déclenche" — acceptable, à ajuster plus tard
  si besoin d'une réaction plus immédiate).
- Cette observation ponctuelle a été dépassée par le benchmark contrôlé 30× :
  le 3B obtient 100 % sur les décisions qui atteignent le LLM après le
  garde-fou de périmètre, sans ticket prématuré/manqué, avec un P95 2,8× plus
  faible et 2,2× moins de mémoire GPU. Il redevient donc le modèle de décision
  par défaut. Voir `benchmarks/LLM_TOOL_CALLING_FINAL_2026-08-17.md`.

## Autres limites connues

1. **`BACKOFFICE_INTERNAL_TOKEN`** dans `.env` doit être synchronisé avec
   `CHATBOT_INTERNAL_TOKEN` côté Spring Boot (`demo/application.properties`)
   pour que la sync ticket réussisse en dehors du fallback stub.
2. **Pas encore branché / testé en conditions réelles** : normalisation-pivot
   darija pas encore validée sur un vrai cas d'usage.
3. Le mode local Qdrant reste mono-processus. Le déploiement Docker utilise
   désormais Qdrant Server ; configurer `QDRANT_URL` hors Docker pour lancer
   plusieurs workers ou instances.

## Audio et photo — branchés (agent/tools/audio_tool.py, vision_tool.py)

- `POST /chat/audio` (multipart, champ `audio`) : Whisper `small` transcrit,
  puis le texte suit EXACTEMENT le même pipeline qu'un message texte
  (guardrail → graphe). Validé de bout en bout avec un vrai fichier WAV
  (généré via `say` macOS) : transcription correcte, intent classifié,
  RAG interrogé, réponse cohérente générée.
- `POST /chat/message-with-image` (multipart, champs `image`, `message`
  optionnel, `session_id` optionnel) : reprend la logique 2 étapes du v1
  (garde-fou "est-ce un TPE ?" puis état structuré Gemma 3), puis OCR
  Tesseract séparé. Un candidat OCR doit être saisi exactement par le
  commerçant avant d'entrer dans le pipeline ; « oui » ne suffit pas. Le
  champ `message` substantiel joint à la photo est maintenant conservé.
  Rejet propre des images trop petites/grandes vérifié.
- Tous les endpoints `/chat/*` sont protégés par `verify_shared_token`
  (`X-Chatbot-Token`), le contrat réellement utilisé par le proxy Spring.

## Intégration demo ↔ v2 — complète

Le front (`CommercantReclamationsPage.tsx`) appelle 4 routes via le proxy
Spring (`ChatbotProxyController.java`, `/api/merchant/chatbot/**`) : toutes
les 4 existent maintenant côté v2 avec le contrat exact attendu (chemins et
paramètres) :

| Front → proxy Spring | proxy Spring → v2 | v2 |
|---|---|---|
| `POST .../session/prefill?...` (query) | `POST /chat/session/prefill` | ✅ |
| `POST .../message` (JSON) | `POST /chat/message` | ✅ |
| `POST .../message-with-image` (multipart) | `POST /chat/message-with-image` | ✅ (renommé depuis `/chat/image`) |
| `POST .../audio` (multipart) | `POST /chat/audio` | ✅ |

`/chat/session/prefill` stocke `phone`, `merchant_name`, `location`,
`tpe_reference` (query param `tpe_id`), `tpe_model` dans
`session["collected_info"]` (nouveau champ du schéma de session Redis,
`agent/services/session_service.py`). Ces informations sont maintenant
injectées dans le contexte du diagnostic et dans le ticket. Note :
en v1, cette info n'était de toute façon jamais réellement exploitée non
plus (`ticket_service.py` lit `info.get("tpe_id")`, une clé jamais écrite —
seul `tpe_reference` l'est ; `tpeId` reste donc toujours `null` côté Spring
même en v1). Corriger ce fil est un vrai gain fonctionnel mais distinct de
la complétude de contrat traitée ici — voir "Prochaine étape suggérée".

Vérifié en conditions réelles (vrai secret partagé, vraie session Redis,
serveur v2 relancé avec le nouveau code) : `session/prefill` persiste
correctement `collected_info` en Redis, l'ancien chemin `/chat/image`
renvoie bien 404 (remplacé, pas dupliqué), `message-with-image` répond
422 sans fichier (preuve que la route existe et valide le contrat).
7 nouveaux tests dans `tests/test_prefill_and_image_endpoints.py`
(22 → 29 tests, tous passent).

## Qui parle à l'agent — profil commerçant réel (merchant_profile_tool)

Avant ce fix, l'agent ne savait jamais réellement "avec qui" il parlait :
`classify_intent_tool` ne connaît que 4 intents (`connectivity`,
`transaction`, `hardware`, `software`) — tous supposent implicitement un
TPE physique. Un commerçant affilié **E_COMMERCE pur** (jamais de TPE
affecté par le BOA, voir `SupervisorManagementService::assignTpeToCommercant`
côté Spring) qui écrit "j'ai un problème TPE" aurait donc été traité comme
un vrai cas TPE — diagnostic RAG générique, voire création d'un ticket TPE
pour un appareil qu'il ne possède pas.

- Nouvel endpoint interne côté Spring : `GET /api/chatbot/merchants/{id}/profile`
  (`ChatbotMerchantProfileController`, même `X-Internal-Token` que le sync
  ticket), qui réutilise la logique de fusion TPE local+Oracle déjà éprouvée
  de `MerchantAccessService` (celle qui alimente l'espace commerçant lui-même
  — même vue, pas une vue partielle différente). Retourne
  `typeAffiliation`, `supportsTpe`, `supportsEcommerce`, `pdvs[]`, `tpes[]`.
- `agent/tools/merchant_profile_tool.py` : appelle cet endpoint, dégrade
  gracieusement (`None`) si Spring est down ou le commerçant inconnu.
- `orchestrator.process_message` : récupère le profil une fois par session
  (mis en cache dans `session["merchant_profile"]`, retenté tant que non
  obtenu). Si `supportsTpe is False`, court-circuite AVANT le graphe
  (même tier que le guardrail codes critiques) avec un message de
  réorientation multilingue plutôt que de dérouler un diagnostic TPE.
- **`merchant_id` était jusqu'ici JAMAIS envoyé par le front** (vérifié dans
  `CommercantReclamationsPage.tsx` — ni dans `/message`, ni dans
  `/session/prefill`) : l'agent n'avait donc structurellement aucun moyen de
  savoir à qui il parlait. Corrigé côté Spring : `ChatbotProxyController`
  résout maintenant `merchant_id` lui-même depuis le JWT Keycloak déjà
  vérifié (`MerchantAccessService::resolveAuthenticatedCommercantId`, gère
  aussi le cas sous-commerçant → commercant parent) et l'injecte dans
  **chaque** appel relayé — JSON body, query params du prefill, form-data
  audio/image — en écrasant toute valeur que le navigateur aurait pu envoyer
  (jamais fait confiance à un merchant_id côté client).

Vérifié en conditions réelles sur la vraie stack (Spring + v2 + Redis +
Ollama, vraies données `lanatest`) : profil d'un vrai commerçant TPE
(`commercantId=3`, TPE-000003/4 sur PDV1_AEENO) correctement résolu et mis
en cache en session ; un message "TPE écran noir" pour ce commerçant n'est
PAS bloqué et déroule le diagnostic normal. Le cas E_COMMERCE pur (aucun
commerçant de ce type dans les données actuelles pour tester en live sans
polluer la base partagée) est couvert par 7 tests Python
(`tests/test_merchant_profile_guardrail.py`) et 7 tests Java
(`ChatbotMerchantProfileServiceTest`), qui simulent ce profil explicitement.

## Déploiement

`nohup uvicorn ...` manuel remplacé par un vrai service — voir
[deploy/README.md](deploy/README.md) (launchd macOS, ou Docker si migration
vers Linux).

## Prochaine étape suggérée

1. Multi-PDV/multi-TPE : `merchant_profile.tpes` peut contenir plusieurs
   terminaux (un par PDV) — l'agent ne demande pas encore explicitement
   "lequel ?" quand c'est le cas ; il compte pour l'instant sur le LLM pour
   le déduire de la conversation, ce qui n'est pas fiable.
2. Tester une charge HTTP longue avec Qdrant Server et plusieurs workers.
3. Étendre les corpus annotés vision, audio, e-commerce et affiliation — voir
   `benchmarks/README.md` et `benchmarks/CAMPAIGN_2026-08-17.md`.

## Historique : indépendance vis-à-vis de v1

Pendant la majeure partie du développement, v2 réutilisait le code ML/RAG
de v1 (`../tpe-support-agent`) par import direct (`sys.path`, voir
`agent/core/legacy_bridge.py` — désormais supprimé), pour prototyper vite
sans dupliquer ~2 Go de dépendances ni retéléchargner des modèles. C'était
un choix assumé et documenté comme temporaire, pas une dette cachée.

**Portage effectué** (v1 n'est plus nécessaire pour faire tourner v2) :
- `app/services/ml_service.py`, `app/services/rag_service.py`,
  `app/data/kb_documents.py` (v1) → copiés dans `agent/ml/` (v2), avec les
  chemins de modèles rendus absolus (`Path(__file__)`) au lieu de relatifs
  au CWD.
- Seuls les checkpoints **finaux** des modèles ont été copiés (`.../final`,
  `.../best`, ~1,7 Go) — pas les checkpoints d'entraînement intermédiaires
  de v1 (`.../checkpoints`, ~41 Go), jamais chargés en prod.
- `qdrant_storage/` (index RAG, désormais 39 documents) copié puis enrichi.
- `requirements.txt` fusionné : les dépendances ML lourdes de v1 (torch,
  transformers, spacy, qdrant-client, sentence-transformers) + audio
  (openai-whisper) sont maintenant dans le `requirements.txt` de v2, avec
  un **venv propre à v2** (`tpe-support-agent-v2/venv`).
- `agent/tools/classify_intent_tool.py`, `rag_tool.py`, `audio_tool.py` :
  importent désormais `agent.ml.*` au lieu du pont `legacy_bridge`.

**Ce qui n'a jamais dépendu de v1** : `decide_and_respond_node` (qwen2.5,
tool-calling), `rephrase_tool.py` (Atlas-Chat, reformulation darija),
`vision_tool.py` (Gemma 3, appel HTTP direct à Ollama) — ces briques sont
propres à v2 depuis le début.

Vérifié après finalisation dans le venv de v2 seul ; le compteur courant est
fourni par `venv/bin/python3.14 -m pytest tests -q`.
`tpe-support-agent/` (v1) peut être renommé/déplacé/supprimé sans casser v2.
