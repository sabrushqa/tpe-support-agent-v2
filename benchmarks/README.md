# Benchmarking — TPE Support Agent v2

Ce dossier transforme les choix de modèles en résultats reproductibles. Les
corpus sont versionnés en JSONL et les rapports contiennent les prédictions
cas par cas, pas uniquement une moyenne.

## Suites disponibles

- `topic` : séparation support/affiliation LanaCash vs hors-sujet. Mesures :
  accuracy, précision, rappel, spécificité, F1 et surtout **false accept
  rate**. Le corpus contient le cas réel `brunch -> p`.
- `intent` : classification DarijaBERT/XLM-R. Mesures : accuracy, macro-F1,
  matrice de confusion, F1 par classe et faux positifs hors-domaine.
- `rag` : récupération des procédures. Mesures : Recall@K, MRR et latence.
- `media` : corpus réels audio/vision. Mesures : WER, accuracy et taux de
  faux-acceptés. Les fichiers exemple sont des schémas, pas des résultats.

## Exécution

Depuis la racine du projet :

```bash
venv/bin/python3.14 -m benchmarks.run --suite all
```

Le benchmark `topic` utilise par défaut uniquement le seuil Qdrant, ce qui
permet de mesurer précisément la séparation de l'embedding. Pour mesurer le
pipeline hybride réellement utilisé, avec confirmation Qwen :

```bash
venv/bin/python3.14 -m benchmarks.run --suite topic --topic-llm
```

Les résultats JSON et Markdown sont écrits dans `benchmarks/results/`.

Pour évaluer les médias réels, copier les manifests exemple sans versionner
les données personnelles, puis lancer :

```bash
venv/bin/python3.14 -m benchmarks.media audio chemin/audio.jsonl --output benchmarks/results/audio.json
venv/bin/python3.14 -m benchmarks.media vision chemin/vision.jsonl --output benchmarks/results/vision.json
```

## Décision et tool-calling multi-modèles

Cette suite appelle directement l'API native Ollama avec le même schéma
`escalate_to_ticket` pour comparer les modèles installés :

```bash
venv/bin/python3.14 -m benchmarks.decision \
  --models qwen2.5:3b qwen2.5:7b-instruct \
  --repetitions 30
```

Elle mesure la décision correcte, les vrais tool-calls structurés, les
escalades prématurées/manquées, les marqueurs de faits inventés, les erreurs
et la latence P50/P95, le débit de génération et l'empreinte modèle/GPU.
Les appels ne créent aucun vrai ticket. Le rapport final comparant Qwen,
Llama et Mistral est dans `LLM_TOOL_CALLING_FINAL_2026-08-17.md`.

## Charge Ollama

```bash
venv/bin/python3.14 -m benchmarks.load \
  --model qwen2.5:7b-instruct --concurrency 1 5 10 --total 10
```

La suite mesure débit, taux d'erreur et latence P50/P95 à chaque niveau de
concurrence. Elle teste le moteur d'inférence ; la charge HTTP complète du
chatbot nécessite aussi Redis et le proxy Spring.

## Règles de comparaison

1. Utiliser exactement les mêmes fichiers JSONL pour tous les candidats.
2. Fixer la température, le matériel, les versions et le nombre de répétitions.
3. Effectuer au moins 30 répétitions pour une décision LLM non déterministe.
4. Publier P50/P95, RAM/VRAM et erreurs, pas uniquement la qualité moyenne.
5. Ne jamais ajuster un seuil sur le même corpus que celui présenté comme test.

Séparer idéalement les données en `calibration` (choix du seuil) et `test`
(mesure finale). Les petits corpus présents ici sont une base initiale et
doivent être enrichis avec des formulations réelles anonymisées.

## Critères métier conseillés

- Hors-sujet : false accept rate cible `0 %` sur les cas critiques et `< 2 %`
  globalement.
- RAG : Recall@3 cible `>= 95 %`, avec `100 %` pour les codes critiques.
- Intent : macro-F1 cible `>= 90 %`; aucune confiance élevée sur le hors-domaine.
- Latence texte : P95 cible à définir selon le matériel, recommandation `< 5 s`.

Le choix final ne doit pas être une simple moyenne. Pour le modèle agentic,
la priorité est : décision correcte, tool-call structuré, résumé fidèle,
absence de faux ticket, puis latence et mémoire.

## Reformulation Darija et franco

```bash
venv/bin/python3.14 -m benchmarks.darija \
  --models hf.co/QuantFactory/Atlas-Chat-2B-GGUF:Q4_K_M \
           hf.co/QuantFactory/Atlas-Chat-9B-GGUF:Q4_K_M \
           qwen2.5:7b-instruct \
  --repetitions 30
```

Le rapport final et la grille humaine aveugle sont décrits dans
`DARIJA_FINAL_2026-08-17.md`.

## Vision et audio

Les comparaisons LLaVA/Gemma et Whisper Base/Small, leurs corpus et limites
sont documentées dans `VISION_AUDIO_FINAL_2026-08-17.md`.

Le corpus vision web sous licences ouvertes peut être régénéré avec :

```bash
venv/bin/python -m benchmarks.collect_vision_commons
```

Il écrit les images dans `data/vision_commons/` et leurs sources, auteurs,
licences et labels dans `data/vision_commons.jsonl`. Quatre cas difficiles
synthétiques (net, recadré, flou et écran noir) sont versionnés dans
`data/vision_synthetic/` avec le manifest `data/vision_synthetic.jsonl`.
