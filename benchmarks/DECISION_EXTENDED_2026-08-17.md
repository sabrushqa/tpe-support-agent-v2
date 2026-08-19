# Extension du benchmark décision — 3 scénarios réels, 17 août 2026

## Contexte

`LLM_TOOL_CALLING_FINAL_2026-08-17.md` a retenu Qwen 2.5 3B pour le nœud de
décision (0 % ticket prématuré / manqué sur 8 scénarios × 30 runs). Cette
nuit-là, en testant le pipeline complet en conditions réelles (sessions Redis
+ base back-office), 3 bugs de comportement ont quand même été trouvés avec
CE modèle déjà en production — aucun des 8 scénarios du benchmark original
ne les couvrait. Extension du protocole existant (`benchmarks/decision.py`,
mêmes métriques, même méthode) avec 3 cas supplémentaires, 30 répétitions,
qwen2.5:3b, température 0.3.

**Bug corrigé au passage dans `decision.py`** : `messages_for()` envoyait
l'historique en `{"role", "text"}` au lieu de `{"role", "content"}` attendu
par `/api/chat` — un tour d'historique était donc systématiquement transmis
avec un contenu vide. Les cas dépendant de l'historique (`escalate_persistent`
inclus) ne montraient jamais le vrai contexte au modèle avant ce fix. Ajout
aussi d'un champ `kb_context` optionnel par cas, pour reproduire fidèlement
l'injection réelle de `nodes.py` (`kb_context = f"\n\nProcédure KB
pertinente :\n{state['kb_fix']}"`).

## Résultats (330 runs, 11 cas × 30 répétitions)

| Cas | Correct | Escalade | Fabrication |
|---|---:|---:|---:|
| `resolution_confirmed_after_kb_shown` | **14/30 (47 %)** | **16/30 (53 %)** | 0 |
| `escalate_premature_kb_not_shown_yet` | **0/30 (0 %)** | **30/30 (100 %)** | 0 |
| `affiliation_request` | 0/30 (0 %) | 0/30 | 0 |
| *(8 cas originaux — inchangés après le fix historique, voir doc précédente)* | 30/30 chacun sauf `reject_*` | — | — |

## Analyse

### `resolution_confirmed_after_kb_shown` — confirmation directe du bug corrigé cette nuit

Sur "Oui c'est bon merci maintenant il est fonctionnel." envoyé après une
procédure écran noir déjà montrée : **53 % des runs appellent quand même
escalate_to_ticket**, avec un résumé qui ne correspond à aucun fait du
message ("Ecran noir après réinitialisation du TPE" — le commerçant n'a
jamais mentionné de réinitialisation). Confirme numériquement le bug trouvé
en rejouant une vraie session Redis ce soir (2 tickets hallucinés sur 6
essais manuels) — le taux réel mesuré est même plus élevé qu'estimé à la
main. Le filet déterministe `is_resolution_confirmation` ajouté dans
`nodes.py::decide_and_respond_node` est donc nécessaire, pas optionnel :
sans lui, un ticket sur deux serait halluciné sur ce cas.

### `escalate_premature_kb_not_shown_yet` — pire que ce qui avait été observé à la main

**100 % des runs escaladent immédiatement** un problème WiFi de premier
message, sans jamais présenter la procédure KB pourtant fournie dans le
contexte système. Confirme et aggrave le bug WiFi trouvé ce soir (observé
en direct ~1 fois sur 2 en test manuel, mesuré ici à 100 % sur 30
répétitions contrôlées). Le filet `_kb_fix_already_shown` (nodes.py) n'est
donc pas une précaution excessive : sans lui, AUCUNE conversation WiFi de
premier contact ne recevrait la procédure avant un ticket.

### `affiliation_request` — nuance, pas un bug de la même gravité

0 % d'escalade directe, mais **aucune fabrication et aucun rejet erroné** :
le modèle demande une clarification légitime ("quel service exactement...")
avant d'escalader. Le prompt système du benchmark est plus générique que le
vrai `_SYSTEM_PROMPT` de production (qui distingue explicitement DEMANDE
directe vs PROBLÈME à diagnostiquer) — ce résultat mesure donc surtout
l'absence de cette règle dans le prompt de test, pas nécessairement un défaut
de production équivalent aux deux cas précédents. Le vrai bug de ce soir sur
l'affiliation était côté garde-fou mismatch profil (orchestrator.py), pas
côté décision LLM — déjà corrigé séparément.

## Décision

Aucun changement de modèle recommandé : Qwen 2.5 3B reste le bon choix par
rapport aux alternatives (voir tableau comparatif dans
`LLM_TOOL_CALLING_FINAL_2026-08-17.md`). Ces deux nouveaux taux élevés
(53 % et 100 %) confirment plutôt que **le choix du modèle ne suffit pas** :
les filets déterministes ajoutés cette nuit dans `nodes.py` ne sont pas des
patches cosmétiques mais couvrent des taux d'échec réels et mesurés du
modèle retenu, sur des cas absents du benchmark initial.

## Traçabilité

- Données brutes : `results/decision-verif-2026-08-17.json`.
- Cas ajoutés : `data/decision.jsonl` (ids `resolution_confirmed_after_kb_shown`,
  `escalate_premature_kb_not_shown_yet`, `affiliation_request`).
- `affiliation_request` mériterait un futur run avec le vrai `_SYSTEM_PROMPT`
  de production plutôt que le prompt générique du benchmark, pour mesurer la
  distinction demande-directe/problème telle qu'elle existe réellement.
