# Livraison entreprise — TPE Support Agent v2

## Artefacts

- image applicative `lanacash/tpe-support-agent-v2:<version>` ;
- images tierces `redis:7.4-alpine` et `qdrant/qdrant:v1.15.4` ;
- `deploy/docker/docker-compose.yml` ;
- `.env.example` sans secret ;
- rapports `coverage.xml` et `test-results.xml` ;
- résultat SonarQube et scan de vulnérabilités de l'image.

Les modèles du dossier `models/` (environ 1,6 Go) sont ignorés par Git mais
embarqués dans l'image. La release officielle doit donc être l'image publiée
dans un registre privé, identifiée par son tag et son digest SHA-256 ; un clone
Git seul ne constitue pas une livraison complète.

## Construire et valider

```bash
docker compose -f deploy/docker/docker-compose.yml build
docker compose -f deploy/docker/docker-compose.yml up -d
docker compose -f deploy/docker/docker-compose.yml ps
curl --fail http://127.0.0.1:9100/health/live
curl --fail http://127.0.0.1:9100/health/ready
```

`/health/live` vérifie le processus. `/health/ready` vérifie la configuration,
Redis, Qdrant, Ollama et la présence exacte des modèles texte et vision.

## Configuration obligatoire

Copier `.env.example` vers `.env` et remplacer toutes les valeurs `changeme`.
Les deux secrets suivants doivent être synchronisés avec Spring Boot :

- `CHATBOT_SHARED_TOKEN` : authentification de toutes les routes `/chat/*` ;
- `BACKOFFICE_INTERNAL_TOKEN` : profil commerçant et synchronisation ticket.

Ne jamais transmettre `.env` avec le code. En entreprise, injecter ces valeurs
depuis Vault, Docker Secrets ou le gestionnaire de secrets de la plateforme.

## Publication

```bash
docker tag docker-tpe-support-agent-v2:latest \
  registry.entreprise.ma/lanacash/tpe-support-agent-v2:1.0.0
docker push registry.entreprise.ma/lanacash/tpe-support-agent-v2:1.0.0
docker image inspect \
  registry.entreprise.ma/lanacash/tpe-support-agent-v2:1.0.0 \
  --format '{{json .RepoDigests}}'
```

Déployer ensuite par digest, jamais uniquement avec `latest`.

## Recette minimale

1. Les tests unitaires passent et la couverture reste supérieure à 80 %.
2. Le test d'intégration Redis passe.
3. Les trois conteneurs deviennent `healthy`.
4. Une requête sans `X-Chatbot-Token` est rejetée.
5. Le code critique `97` contourne le LLM et retourne la réponse figée.
6. Une conversation standard interroge le RAG et Ollama.
7. Une escalade crée réellement un ticket dans `demo`, sans fallback local.
8. Les parcours image et audio sont validés avec des fichiers réels.
9. Le Quality Gate SonarQube et le scan d'image sont verts.

## Retour arrière

Conserver l'image précédente dans le registre. En cas d'incident, remplacer le
digest applicatif par celui de la version précédente et redéployer. Les volumes
Redis et Qdrant ne doivent pas être supprimés pendant un rollback applicatif.
