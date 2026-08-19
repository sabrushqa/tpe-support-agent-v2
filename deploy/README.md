# Déploiement v2

`v2` est maintenant **autonome** (voir README principal "Historique :
indépendance vis-à-vis de v1") : plus de couplage `legacy_bridge.py`/
`sys.path` vers `../tpe-support-agent`. Une image Docker de v2 se suffit à
elle-même (code + ~1,7 Go de modèles ML + index RAG), sans montage d'un
checkout v1 sur l'hôte.

Deux options sont fournies ici.

## Option recommandée ici : `launchd` (macOS)

C'est l'équivalent macOS d'une unité systemd — la machine cible actuelle
est un Mac, pas un serveur Linux. Redémarre v2 automatiquement en cas de
crash, sans avoir à relancer `nohup` à la main.

```bash
mkdir -p deploy/logs
cp deploy/launchd/com.lanacash.tpe-support-agent-v2.plist ~/Library/LaunchAgents/
launchctl load ~/Library/LaunchAgents/com.lanacash.tpe-support-agent-v2.plist
```

Arrêter : `launchctl unload ~/Library/LaunchAgents/com.lanacash.tpe-support-agent-v2.plist`
Logs : `deploy/logs/v2.out.log` / `deploy/logs/v2.err.log`

⚠️ Vérifier que les chemins absolus dans le `.plist` correspondent à
l'emplacement réel du projet avant de charger.

## Option Docker (recommandée pour un serveur Linux / prod)

```bash
cd tpe-support-agent-v2
docker compose -f deploy/docker/docker-compose.yml up --build
```

L'image contient le code v2 et ses modèles ML (`models/`, `qdrant_storage/`)
— rien à monter depuis l'extérieur. Redis est inclus dans ce compose ;
Ollama (avec `qwen2.5` + `llava` pull), Keycloak et `demo` restent externes
(déjà déployés séparément, comme en dev).

## Fait

~~`ml_service`/`rag_service` devraient devenir un micro-service HTTP interne
séparé~~ — au lieu de ça, ils ont été **portés directement dans v2**
(`agent/ml/`), ce qui atteint le même objectif de découplage (image Docker
autonome, pas de dépendance filesystem à v1) sans la complexité
opérationnelle d'un micro-service HTTP séparé à faire tourner en plus.
