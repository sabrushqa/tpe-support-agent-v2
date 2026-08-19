# Baseline locale — 17 août 2026

Configuration : modèles locaux actuels, Qdrant embarqué, top-k 3, détection
de sujet par seuil Qdrant seul (sans confirmation Qwen). Cette baseline est
initiale : les corpus doivent être élargis avant toute conclusion définitive.

| Suite | Résultat principal | Signal important |
|---|---:|---|
| Pertinence | Accuracy 81,82 %, F1 83,33 % | Faux-acceptés 11,11 % |
| Intention | Accuracy 70 %, macro-F1 61,11 % | 100 % des cas `unknown` mal acceptés |
| RAG | Recall@3 77,78 %, MRR 72,22 % | Échecs Ethernet et code 51 |

## Conclusions immédiates

1. Le seuil embedding `0.35` ne suffit pas seul. Il rejette notamment des
   demandes e-commerce légitimes, car la KB actuelle est centrée TPE.
2. Le cas réel `brunch -> p` est faussement accepté : le corpus reproduit
   donc bien la contamination de contexte montrée dans l'interface.
3. DarijaBERT ne possède pas de vraie classe hors-domaine : les trois cas
   attendus `unknown` sont classés avec une intention métier.
4. Le RAG actuel n'atteint pas encore la cible proposée de 95 % en Recall@3.

Ces résultats ne signifient pas que les modèles sont définitivement mauvais.
Ils établissent une référence mesurable à battre après modification de la
taxonomie, enrichissement de la KB ou remplacement d'un modèle.
