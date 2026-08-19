# Limites restantes — état corrigé au 17 août 2026

## Résultats obtenus

- RAG étendu à 39 documents (TPE, SoftPOS, QR, e-commerce et affiliation) :
  Recall@3 **100 %**, MRR **100 %** sur 14 requêtes annotées.
- Capture réelle du portail LanaCash : rejetée comme `not_a_tpe` par le pipeline vision ;
  elle n'est plus décrite comme une panne de terminal physique.
- Décision préliminaire répétée, 10 passages × 8 cas × 2 modèles :

| Modèle | Accuracy | Tool-call attendu | Escalade prématurée | Escalade manquée | P95 |
|---|---:|---:|---:|---:|---:|
| Qwen 2.5 3B | 76,25 % | 100 % | 0 % | 0 % | 2,32 s |
| Qwen 2.5 7B Instruct | 77,50 % | 86,67 % | 20 % | 13,33 % | 4,12 s |

Ce résultat préliminaire a été remplacé par une campagne Qwen 30× et une
qualification Llama/Mistral. Qwen 3B est désormais retenu pour la décision ;
voir `LLM_TOOL_CALLING_FINAL_2026-08-17.md`. Le hors-sujet, les codes critiques
et les escalades obligatoires restent protégés par des garde-fous
déterministes avant le modèle.

## Corrigé techniquement

- Qdrant Server est configurable avec `QDRANT_URL`/`QDRANT_API_KEY` et inclus
  dans le déploiement Docker ; le mode fichier reste réservé au développement.
- L'index est invalidé par empreinte SHA-256 du contenu, pas uniquement par le
  nombre de documents.
- Les codes et canaux explicites utilisent un filtre de métadonnées avant la
  similarité sémantique.
- Un évaluateur versionné calcule maintenant WER audio, accuracy vision et
  taux de faux-acceptés à partir de manifests réels.

## Ce qui exige encore des données humaines

Les résultats synthétiques ne remplacent pas 20–50 audios réels bruités,
des photos de chaque modèle de TPE/SoftPOS utilisé, ni une notation Darija par
plusieurs locuteurs. Les formats d'import sont présents dans `benchmarks/data` ;
aucune valeur de WER ou de naturalité n'est inventée avant réception du corpus.
