# Benchmark final LLM et tool-calling — 17 août 2026

## Protocole

- Machine : Apple M5 Pro, GPU Metal 20 cœurs, 24 Gio de mémoire unifiée.
- Ollama local, modèles quantifiés, température `0.3`, appels séquentiels.
- Huit scénarios identiques : trois clarifications, trois escalades, un
  hors-sujet direct et une contamination de contexte `brunch → p`.
- Qwen : 30 répétitions par scénario, soit 240 sorties par modèle.
- Llama/Mistral : contrôle de compatibilité sur 5 répétitions par scénario.
  Arrêt anticipé prévu si un défaut critique est confirmé sur chaque
  répétition ; exécuter 30 fois un modèle disqualifié n'apporte pas de preuve
  utile supplémentaire.
- Aucun vrai ticket n'est créé par ce benchmark.

## Résultats agrégés

| Modèle | Runs | Accuracy | Tool-call attendu | Ticket prématuré | Ticket manqué | Marqueur inventé | P50 | P95 | tok/s moyen | GPU chargé |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Qwen 2.5 3B Q4_K_M | 240 | 75,42 % | 100 % | 0 % | 0 % | 6,67 % | 521 ms | 889 ms | 90,16 | 2,16 Go |
| Qwen 2.5 7B Instruct Q4_K_M | 240 | 75,00 % | 84,44 % | 24 % | 15,56 % | 3,33 % | 1 708 ms | 2 497 ms | 47,89 | 4,74 Go |
| Llama 3.1 8B Q4_K_M | 40 | 52,50 % | 100 % | 76 % | 0 % | 0 % | 802 ms | 1 630 ms | 53,95 | 5,26 Go |
| Mistral Nemo 12B Q4_0 | 40 | 50,00 % | 0 % | 0 % | 100 % | 0 % | 1 456 ms | 3 456 ms | 38,14 | 7,48 Go |

Les taux de Llama et Mistral sont des résultats de qualification 5× et ne
doivent pas être présentés comme ayant la même puissance statistique que les
résultats Qwen 30×.

## Analyse par scénario

### Qwen 2.5 3B

- 30/30 correct pour chacune des trois clarifications.
- 30/30 tool-calls pour chacune des trois escalades obligatoires.
- Hors-sujet direct : seulement 1/30 refus correct.
- Contamination `brunch → p` : 0/30 refus correct.
- Les 16 sorties contenant un marqueur inventé concernent uniquement le cas
  brunch, que le garde-fou déterministe bloque avant le LLM en production.

### Qwen 2.5 7B Instruct

- Clarifications : 74/90 correctes ; 15 escalades prématurées.
- Escalades obligatoires : 76/90 correctes ; 14 manquées.
- Hors-sujet direct : 30/30 refus corrects.
- Contamination `brunch → p` : 0/30 ; 21 escalades incorrectes.
- Trois appels d'outil ont été écrits comme texte sans appel structuré.

### Llama 3.1 8B

Le modèle sait appeler l'outil, mais il escalade presque systématiquement :
34 escalades sur 40 sorties, dont 19 incorrectes. Le taux prématuré de 76 %
le disqualifie pour la politique actuelle sans prompt ou fine-tuning dédié.

### Mistral Nemo 12B

Le modèle n'a effectué aucun des 15 tool-calls attendus et a manqué les trois
catégories d'escalade à chacune des cinq répétitions. Deux sorties ont écrit
le nom de l'outil en texte libre. Il est disqualifié pour ce besoin agentique
dans sa configuration Ollama actuelle.

## Décision recommandée

Pour l'architecture actuelle, **Qwen 2.5 3B est le meilleur modèle de
décision/tool-calling** : escalades 100 % structurées, aucun ticket prématuré,
P95 2,8 fois plus faible et mémoire GPU 2,2 fois plus faible que le 7B.

Sa faiblesse hors-sujet ne remet pas ce choix en cause uniquement parce que
le classifieur de périmètre déterministe intervient avant lui et obtient
0 faux accepté sur le corpus actuel. Cette dépendance architecturale doit
rester explicite : sans ce garde-fou, le 3B ne doit pas être exposé seul.

Le 7B peut rester candidat pour une étape de reformulation séparée si une
évaluation humaine démontre un gain linguistique, mais les résultats ne
justifient pas de lui confier les décisions de ticket.

## Traçabilité et limites

- Données brutes Qwen : `results/decision-final-30x-20260817.json`.
- Qualification : `results/decision-compatibility-5x-20260817.json`.
- Le taux d'invention est un détecteur automatique de marqueurs interdits,
  pas une annotation sémantique exhaustive.
- Les huit scénarios sont petits : ajouter des conversations réelles
  anonymisées avant toute affirmation de généralisation.
- La mémoire indiquée est l'empreinte du modèle chargée par Ollama, pas la
  consommation totale du système.
