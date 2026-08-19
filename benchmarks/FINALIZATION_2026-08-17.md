# Finalisation après benchmark — 17 août 2026

## Corrections livrées

- Périmètre élargi à TPE, SoftPOS, QR, e-commerce et affiliation.
- Les demandes métier explicites contournent le filtre sémantique centré TPE.
- Les tours hors-sujet restent auditables dans Redis mais sont exclus du
  contexte transmis au RAG et aux LLM.
- Les entrées inexploitables d'un caractère sont traitées de façon
  déterministe ; le contournement `brunch -> p` est fermé.
- Un intent déjà diagnostiqué permet les réponses de suivi vagues, sans
  autoriser un nouveau sujet explicitement hors périmètre.
- Le seuil dur d'escalade est appliqué avant Qwen et avant la branche des
  codes inconnus : aucune inférence inutile et aucune boucle infinie.
- Une session ne peut plus être réattribuée à un autre commerçant.
- Messages limités à 4 000 caractères ; images décodées et vérifiées,
  formats et nombre de pixels bornés.
- La vision échoue désormais de manière fermée quand l'analyse est
  indisponible, au lieu d'accepter l'image sans preuve.
- Defaults initialement alignés sur `qwen2.5:7b-instruct` et `llava:7b` ; la
  campagne finale 30× retient ensuite `qwen2.5:3b` pour la décision.
- Ajout de `/health/live` et `/health/ready` avec Redis, Qdrant et Ollama.

## Validation

- Suite complète initiale : **149/149 tests réussis** ; les campagnes
  ultérieures ont encore enrichi la couverture. Le compteur courant est
  publié par l'exécution complète de `pytest`.
- Readiness séquentielle réelle : HTTP 200, Redis/Qdrant/Ollama/vision OK.
- Benchmark périmètre après correction : accuracy, précision, rappel,
  spécificité et F1 à **100 % sur le corpus initial de 22 cas** ; faux
  acceptés **0 %**.
- Retest réel Redis + Ollama : `brunch` est refusé, puis `p` reçoit une
  demande de reformulation ; aucun ticket et aucune recommandation inventée.

## Limites restantes assumées

- 22 cas ne suffisent pas pour revendiquer 100 % en production ; élargir le
  corpus avec des messages réels anonymisés.
- Cette limite initiale est corrigée : RAG à 39 documents, avec procédures
  d'orientation SoftPOS, QR, e-commerce et affiliation.
- LLaVA n'est pas validé : un contre-exemple réel a produit une hallucination.
- Le mode Qdrant embarqué verrouille le stockage entre processus. La readiness a
  correctement renvoyé 503 lorsqu'un benchmark parallèle détenait le verrou,
  puis 200 après libération. Qdrant Server est maintenant configurable et
  inclus dans le Compose pour plusieurs workers.
- Benchmark Qwen 3B/7B répété 30 fois et qualification Llama/Mistral terminés ;
  voir `LLM_TOOL_CALLING_FINAL_2026-08-17.md`.
