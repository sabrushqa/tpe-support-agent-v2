# Benchmark Darija — Atlas 2B, Atlas 9B et Qwen 7B

## Protocole

- 10 messages métier couvrant codes 97/51/401, montant, référence TPE,
  Wi-Fi, Ethernet, SoftPOS, NFC, QR et fidélité d'un résumé de ticket.
- Deux cibles par message : Darija en alphabet arabe et franco-arabe latin.
- 30 répétitions par message et cible : **600 sorties par modèle**, soit
  **1 800 sorties**.
- Même machine Apple M5 Pro avec 24 Gio de mémoire unifiée, Ollama local,
  température 0,3 et appels séquentiels.
- Contrôles automatiques : conservation exacte des termes imposés, alphabet,
  marqueurs interdits, erreurs, P50/P95, tokens/s et mémoire GPU.
- Naturalité et fidélité sémantique : grille humaine aveugle de 60 sorties.

## Résultats automatiques

| Modèle | Termes exacts | Alphabet conforme | Marqueur interdit* | P50 | P95 | tok/s | GPU |
|---|---:|---:|---:|---:|---:|---:|---:|
| Atlas-Chat 2B Q4_K_M | 33,00 % | 50,00 % | 0 % | 428 ms | 620 ms | 110,59 | 2,01 Go |
| Atlas-Chat 9B Q4_K_M | 45,83 % | 72,17 % | 0 % | 1 030 ms | 1 431 ms | 39,72 | 6,57 Go |
| Qwen 2.5 7B Instruct Q4_K_M | **65,17 %** | **95,67 %** | 0 % | 640 ms | 841 ms | 53,45 | 4,74 Go |

\* La recherche de marqueurs interdits est lexicale et ne détecte pas une
invention exprimée avec des synonymes ou traduite en Darija. La grille humaine
est nécessaire avant toute conclusion sur l'absence d'hallucination.

## Résultats par alphabet

| Modèle | Termes — Darija arabe | Alphabet arabe | Termes — franco | Alphabet latin |
|---|---:|---:|---:|---:|
| Atlas 2B | 28,00 % | **100 %** | 38,00 % | **0 %** |
| Atlas 9B | 23,67 % | **100 %** | 68,00 % | 44,33 % |
| Qwen 7B | **32,00 %** | 91,33 % | **98,33 %** | **100 %** |

Atlas 2B ignore systématiquement la consigne franco et répond en alphabet
arabe. Atlas 9B reste instable en franco. Qwen 7B est nettement plus fiable
pour le franco latin.

## Conservation de quelques éléments critiques

Taux sur 60 sorties contenant chaque élément :

| Élément | Atlas 2B | Atlas 9B | Qwen 7B |
|---|---:|---:|---:|
| `97` | 53/60 | **60/60** | 30/60 |
| `401` | 53/60 | **60/60** | **60/60** |
| `2500` | 59/60 | 59/60 | **60/60** |
| `TPE-000003` | 14/60 | 28/60 | **60/60** |
| `NFC` | 55/60 | 44/60 | **58/60** |

Qwen transforme souvent `97` en chiffres arabes dans la cible arabe, ce qui
échoue au contrat de conservation exacte. Atlas 9B est le seul à préserver ce
code 60/60. Inversement, Qwen est nettement meilleur pour la référence TPE.

## Conclusion provisoire

- **Franco-arabe latin : Qwen 7B est le candidat automatique actuel.** Il
  respecte l'alphabet 300/300 et conserve les termes imposés à 98,33 %.
- **Darija arabe : aucun modèle ne peut encore être déclaré vainqueur.** Atlas
  9B préserve mieux le code critique 97 et garantit l'alphabet arabe, mais son
  taux global de termes exacts est faible. Qwen est globalement meilleur mais
  transforme parfois les chiffres et mélange l'alphabet.
- Atlas 2B est rapide et léger, mais il est disqualifié pour le franco et sa
  fidélité exacte est insuffisante pour les messages financiers.

La décision Darija arabe doit attendre deux actions : notation aveugle par au
moins deux locuteurs marocains et post-traitement déterministe réinjectant les
codes/références exacts après reformulation. Sans ce post-traitement, aucune
reformulation LLM ne doit modifier un code critique ou une référence TPE.

## Fichiers de preuve

- `results/darija-final-30x-20260817.json` : 1 800 sorties brutes.
- `results/darija-human-rubric-blind.csv` : 60 sorties à noter.
- `results/darija-human-rubric-blind.key.json` : clé modèle, à ne pas donner
  aux évaluateurs avant la fin de la notation.
- `data/darija_rephrase.jsonl` : corpus versionné.
- `darija.py` : exécuteur reproductible.
