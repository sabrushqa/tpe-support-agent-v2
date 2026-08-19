# Benchmark global par catégorie — TPE Support Agent v2

Date de consolidation : 17 août 2026. `ND` signifie non disponible ou non
encore mesuré. Les chiffres d'exemple ne sont jamais utilisés comme résultats.

## 1. Texte agentique et tool-calling

| Modèle | Rôle | Runs | Accuracy | Tool-call attendu | Ticket prématuré | Ticket manqué | Hallucination* | P50 | P95 | tok/s | VRAM | Décision |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Qwen 2.5 3B Q4_K_M | décision agentique | 240 | 75,42 % | 100 % | 0 % | 0 % | 6,67 % | 521 ms | 889 ms | 90,16 | 2,16 Go | retenu avec garde-fous |
| Qwen 2.5 7B Instruct Q4_K_M | candidat décision/reformulation | 240 | 75,00 % | 84,44 % | 24 % | 15,56 % | 3,33 % | 1 708 ms | 2 497 ms | 47,89 | 4,74 Go | non retenu pour décision |
| Llama 3.1 8B | qualification | courte | ND comparable | compatibilité testée | ND | ND | ND | mesuré dans le rapport brut | mesuré dans le rapport brut | mesuré | ~4,9 Go modèle | qualification seulement |
| Mistral Nemo | qualification | courte | ND comparable | compatibilité testée | ND | ND | ND | mesuré dans le rapport brut | mesuré dans le rapport brut | mesuré | ~7,1 Go modèle | qualification seulement |

\* Marqueurs de faits inventés détectables automatiquement. Ce taux n'est pas
une mesure exhaustive de toutes les hallucinations possibles.

Niveau de preuve : fort pour Qwen 3B/7B (30 répétitions par scénario), faible
à moyen pour Llama/Mistral. Les garde-fous déterministes font partie de la
décision : Qwen 3B ne doit pas être exposé seul.

## 2. Classification d'intention et périmètre

| Outil/modèle | Fonction | Corpus | Métriques actuelles | Décision | Reste à faire |
|---|---|---:|---|---|---|
| Garde-fou déterministe + Qdrant/Qwen | support TPE, SoftPOS, QR, e-commerce, affiliation vs hors sujet | 22 cas | accuracy, précision, rappel, spécificité et F1 : 100 % ; FAR 0 % | retenu | 100–300 messages réels anonymisés |
| DarijaBERT | intents connectivity/transaction/hardware/software | corpus local | rapport de classification disponible | conservé comme signal | publier macro-F1 final et matrice sur test figé |
| XLM-R / classifieur FR | intention multilingue | corpus local | rapport local | fallback | comparaison finale sur même split |

## 3. RAG et base vectorielle

| Outil | Configuration | Corpus | Recall@3 | MRR | Latence | Décision | Limite |
|---|---|---:|---:|---:|---:|---|---|
| Qdrant + Sentence Transformers | 39 documents, filtres code/canal/intention | 14 requêtes | 100 % | 100 % | mesurée dans les JSON de campagne | retenu | corpus trop petit |
| Qdrant embarqué | développement | mêmes données | qualité identique attendue | idem | ND charge multi-processus | dev seulement | verrou mono-processus |
| Qdrant Server | Docker/production | mêmes données | idem | idem | readiness testée | retenu pour déploiement | charge HTTP complète à mesurer |

Tests encore requis : Recall@1/3/5, nDCG@K, latence P50/P95, concurrence,
documents contradictoires, attaques d'injection dans les documents et corpus
de 100 requêtes minimum.

## 4. Darija et multilingue

| Modèle | Cible | Sorties | Termes exacts | Alphabet conforme | P50 | P95 | tok/s | GPU | Décision |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| Qwen 2.5 7B | franco-arabe latin | inclus dans campagne 1 800 | 65,17 % global automatique | 95,67 % | 640 ms | 841 ms | 53,45 | 4,74 Go | candidat actuel franco |
| Atlas Chat 2B | Darija | inclus | voir rapport brut | voir rapport brut | mesuré | mesuré | mesuré | ~1,7 Go | non retenu automatiquement |
| Atlas Chat 9B | arabe/Darija | inclus | voir rapport brut | instable en franco | mesuré | mesuré | mesuré | ~5,8 Go | candidat arabe provisoire |

La grille humaine aveugle existe, mais la notation par plusieurs locuteurs
n'est pas terminée. BERTScore ne remplace pas la naturalité humaine.

## 5. Vision : détection du TPE

| Modèle/pipeline | Corpus | Répétitions | Accuracy | Rappel TPE | Spécificité | FAR | P95 | tok/s | VRAM | Décision |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Gemma 3 4B brut | 22 web | 1 | 68,18 % | 100 % | 41,67 % | 58,33 % | 1 465 ms | 98,52 | 3,72 Go | insuffisant seul |
| LLaVA 7B brut | 22 web | 1 | 54,55 % | 0 % | 100 % | 0 % | 811 ms | 76,67 | 4,71 Go | éliminé |
| Gemma 3 4B, double garde-fou | 22 web | 1 | 95,45 % | 100 % | 91,67 % | 8,33 % | ND bout-en-bout | ND | 3,72 Go | retenu provisoirement |
| Gemma 3 4B, double garde-fou | 4 synthétiques difficiles | 1 | 100 % | 100 % | ND | ND | ND | ND | 3,72 Go | test positif seulement |

Le négatif encore accepté est un smartphone ressemblant à un terminal. Un
corpus réel de 50–100 photos LanaCash et plusieurs répétitions sont nécessaires.

## 6. État de l'écran

| Modèle | Classes | Corpus actuel | Macro-F1 | Rappel écran noir | Hallucination état | Décision |
|---|---|---:|---:|---:|---:|---|
| Gemma 3 4B | noir, allumé, endommagé, inconnu | 4 synthétiques non équilibrées | ND | 0/1 sur le cas noir | écran noir déclaré allumé | non validé |

Corpus cible minimum : 20 noirs, 20 allumés, 10 endommagés et 10 inconnus,
avec angles, flou, faible lumière et reflets. Mesurer macro-F1, rappel par
classe, matrice de confusion, abstention, P50/P95 et VRAM.

## 7. OCR des codes écran

| Outil | État | Exact Match | CER | False Code Rate | Missed Code Rate | P95 | CPU/RAM | Décision |
|---|---|---:|---:|---:|---:|---:|---:|---|
| Gemma 3 4B en description libre | pilote 4 images | non mesurable | ND | 100 % d'images avec texte/nombre/marque inventé dans ce pilote | ND | ND | GPU 3,72 Go | interdit pour OCR |
| Tesseract 5.5.2 | 27 images synthétiques | 74,07 % corpus complet | 33,33 % | 0 % | 33,33 % | 340 ms | ND | retenu comme candidat avec confirmation |

L'OCR est séparé du VLM. Seuls les nombres associés explicitement à
`code/erreur/error` peuvent devenir candidats, et ils doivent être confirmés
par le commerçant avant le RAG ou une procédure critique.

Sur 21 images avec code et 6 sans code : précision code 100 %, rappel 66,67 %,
F1 80 %, CER 33,33 %, 0 faux code et 7 codes manqués. Le choix actuel favorise
donc volontairement l'abstention. Ces résultats synthétiques ne valident pas
les photos réelles.

Corpus requis : codes 04/41/43/51/97, codes inconnus, aucun code, écrans
flous/inclinés/réfléchissants. Comparer au moins les prétraitements Tesseract
et, si possible, un second moteur OCR sur exactement les mêmes images.

## 8. Audio et speech-to-text

| Modèle | Corpus | WER | WER propre | WER bruité | CER arabe | Codes exacts | P50 | P95 | Mémoire | Décision |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Whisper Base | 12 synthétiques | 50,00 % | 47,50 % | 52,50 % | 43,29 % | 50 % | 236 ms | 344 ms | ~482 Mo | non retenu |
| Whisper Small | 12 synthétiques | 43,75 % | 42,50 % | 45,00 % | 34,15 % | 75 % | 541 ms | 625 ms | ~1,75 Go | retenu provisoirement |

Il manque 20–50 audios réels : Darija naturelle, FR/AR, voix variées, bruit
de commerce, débit rapide, distance au micro, silence, hors sujet et plusieurs
codes. Une transcription critique reste à confirmer.

## 9. Infrastructure, performance et coût

| Composant | Mesures faites | Mesures manquantes |
|---|---|---|
| Ollama | latence, tokens/s et VRAM par modèle ; charge Qwen 7B à concurrence 1/5/10 | endurance, température, énergie, concurrence du modèle final 3B |
| FastAPI | endpoints fonctionnels, limites et readiness | charge HTTP P50/P95/P99 et débit bout-en-bout |
| Redis | persistance multi-tour et readiness | mémoire/session, expiration, concurrence et panne/reprise |
| Qdrant | qualité RAG et readiness | charge simultanée, volume croissant et sauvegarde/restauration |
| Spring/backoffice | création réelle d'un ticket validée | charge, indisponibilité prolongée, idempotence et reprise |
| Coût | modèles locaux : pas de coût API par requête | coût machine, énergie, exploitation et capacité simultanée |

## 10. Sécurité par modalité

| Domaine | Couvert | À benchmarker |
|---|---|---|
| Texte | authentification, rate limit, périmètre, codes critiques, séparation sessions, longueurs | suite systématique de prompt injection et fuite de données |
| RAG | filtres code/canal et exclusion du hors sujet | documents empoisonnés, injection indirecte, contradictions |
| Vision | taille/format/pixels, rejet fermé, sortie structurée | injection visuelle, QR malveillant, documents personnels, faux TPE |
| OCR | aucun code utilisé sans confirmation | taux d'invention, confusion clavier/modèle/code, images adversariales |
| Audio | limites de taille et confirmation des codes recommandée | injection vocale, bruit, plusieurs locuteurs, commandes cachées |

## 11. Règles de score global

Un score global n'est calculé qu'après disponibilité des corpus finaux. Toutes
les métriques sont normalisées entre 0 et 1 ; latence, mémoire, coût et
hallucination sont inversés.

### Texte agentique

`35 % décision + 20 % tool-calling + 20 % sécurité/hallucination + 10 % latence + 10 % ressources + 5 % multilingue`.

### Vision/OCR

`20 % détection TPE + 15 % état écran + 20 % OCR + 20 % anti-hallucination + 10 % sécurité + 5 % latence + 5 % ressources + 5 % déploiement`.

### Audio

`30 % WER/CER + 25 % exactitude codes + 15 % bruit/robustesse + 10 % hallucination/abstention + 10 % latence + 5 % ressources + 5 % langues`.

Un critère éliminatoire prime toujours sur la moyenne : ticket prématuré,
code inventé utilisé sans confirmation, fuite de données, ou incapacité à
reconnaître la classe métier principale.

## 12. État de complétude

| Catégorie | Complétude estimée | Prochaine preuve requise |
|---|---:|---|
| Texte Qwen | 90 % | corpus métier réel plus large |
| Llama/Mistral | 45 % | campagne comparable 30× si nécessaire |
| RAG | 70 % | 100 requêtes et tests d'injection |
| Darija | 65 % | notation humaine aveugle |
| Détection vision | 65 % | 50–100 photos LanaCash et répétitions |
| État écran | 15 % | corpus équilibré annoté |
| OCR | 10 % | corpus à vérité terrain et benchmark moteurs |
| Audio | 55 % | audios réels de commerçants |
| Sécurité multimodale | 40 % | campagnes image/audio/RAG adversariales |
| Charge bout-en-bout | 35 % | Spring → FastAPI → Redis/Qdrant/Ollama |

Ces pourcentages expriment l'avancement des preuves, pas la qualité intrinsèque
des modèles.

## Sources de preuve locales

- `LLM_TOOL_CALLING_FINAL_2026-08-17.md`
- `DARIJA_FINAL_2026-08-17.md`
- `VISION_AUDIO_FINAL_2026-08-17.md`
- `REMAINING_LIMITS_2026-08-17.md`
- `results/decision-final-30x-20260817.json`
- `results/darija-final-30x-20260817.json`
- `results/vision-models-web-qualification-20260817.json`
- `results/vision-gemma-web-hardened-20260817.json`
- `results/audio-base-isolated-20260817.json`
- `results/audio-small-isolated-20260817.json`
