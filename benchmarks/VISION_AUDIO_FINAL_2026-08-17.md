# Benchmark vision et audio — choix des modèles

## Vision : LLaVA 7B contre Gemma 3 4B

### Corpus pilote

- 5 photos de terminaux physiques issues de Wikimedia Commons, avec source et
  licence dans `data/vision_public.jsonl`.
- 1 capture réelle du portail LanaCash, qui ne doit pas être assimilée à une
  photo de terminal.
- 1 photo d'animal, faux positif observé historiquement.
- 5 répétitions par image et modèle : 70 classifications.

Ce corpus mesure la classification physique/non physique. Il ne permet pas
encore de mesurer l'exactitude OCR des codes affichés.

### Classification brute avec le même prompt

| Modèle | Accuracy | Rappel TPE | Faux accepté | Faux rejet | P95 | GPU |
|---|---:|---:|---:|---:|---:|---:|
| LLaVA 7B | 28,57 % | 0 % | 0 % | 100 % | 764 ms | 4,71 Go |
| Gemma 3 4B | 85,71 % | 100 % | 50 %* | 0 % | 1 344 ms | 3,72 Go |

\* Un des deux négatifs, le chien, est accepté à chacune des cinq répétitions.
Le portail est correctement classé `SCREENSHOT` 5/5.

LLaVA échoue de manière trop conservatrice avec le prompt sécurisé : il
répond `NO` aux sept images. Gemma reconnaît tous les terminaux, mais nécessite
une seconde vérification contre les objets hors sujet.

### Pipeline Gemma renforcé

Le pipeline final utilise deux étapes : classification stricte, puis
description neutre qui ne présuppose plus la présence d'un TPE. Il exige une
preuve textuelle de terminal et rejette explicitement animaux, personnes,
documents, smartphones, portails et descriptions indisponibles.

Résultat bout-en-bout : **7/7 images correctes, 0 faux accepté et 0 faux
rejet** sur le corpus pilote. `gemma3:4b` remplace donc `llava:7b` comme modèle
vision par défaut.

### Extension web et images générées

Une seconde campagne ajoute 22 images Wikimedia Commons sous licences
ouvertes : 10 terminaux physiques, 6 animaux et 6 smartphones. Les URLs,
auteurs, licences et labels sont conservés dans `data/vision_commons.jsonl`.
Quatre images difficiles ont aussi été générées séparément : TPE net,
partiellement recadré, flou de mouvement et écran noir avec reflets.

| Corpus | Positifs | Négatifs | Accuracy | Rappel TPE | Spécificité | Faux acceptés |
|---|---:|---:|---:|---:|---:|---:|
| Web ouvert | 10 | 12 | 95,45 % | 100 % | 91,67 % | 8,33 % (1/12) |
| Synthétique difficile | 4 | 0 | 100 % | 100 % | n/a | n/a |

Le faux accepté web est un smartphone de luxe vu de face. Le modèle confond
donc encore certaines formes de téléphone et de terminal. Ces chiffres sont
ceux d'une seule exécution par image et constituent une campagne exploratoire,
pas un intervalle statistique de production.

Le premier essai de description libre a inventé un texte, un nombre, une
marque ou un logo sur **4/4 images synthétiques**, y compris sur l'écran noir.
Après passage à une sortie structurée, le modèle a encore déclaré cet écran
noir comme allumé. Conclusion : Gemma 3 4B est conservé pour le tri visuel
grossier, mais son OCR et son estimation d'état ne sont pas fiables.

Le code de production ne transmet désormais plus la sortie libre au RAG. Il
n'accepte qu'un enum fermé, puis produit un message fixe indiquant que texte,
code et état écran doivent être confirmés par le commerçant. Une sortie non
conforme échoue fermée. Aucun ticket ou diagnostic irréversible ne doit être
déclenché par la vision seule.

### OCR Tesseract séparé

Un corpus contrôlé de 27 images synthétiques a été ajouté : 21 écrans avec
les codes 04, 41, 43, 51, 91, 97 ou 9019 en versions nette, sombre et floue,
plus 6 écrans sans code. Deux prétraitements du recadrage central doivent être
d'accord avant qu'un code devienne candidat.

| Exact Match corpus | Précision code | Rappel code | F1 code | CER | Faux code | Code manqué | P50 | P95 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 74,07 % | **100 %** | 66,67 % | 80 % | 33,33 % | **0 %** | 33,33 % | 289 ms | 340 ms |

Ce réglage privilégie la sécurité : aucun faux code sur le pilote, au prix de
sept abstentions, principalement sur les images floues. L'API retourne le
code comme candidat et demande explicitement sa confirmation ; elle ne
déclenche ni RAG critique ni ticket sur la seule sortie OCR.

Cette décision reste provisoire jusqu'à un corpus de 50–100 photos des modèles
LanaCash réels et annotées manuellement. L'OCR doit être benchmarké séparément
avec vérité terrain caractère par caractère avant toute réactivation.

## Audio : Whisper Base contre Small

### Corpus synthétique contrôlé

- 3 phrases françaises et 3 phrases Darija en alphabet arabe.
- Versions propres et avec bruit rose : 12 audios.
- Codes 97 et 51 présents dans huit échantillons codés.
- Voix système françaises et arabe, WAV mono 16 kHz.

| Modèle | WER global | WER propre | WER bruité | CER arabe | Codes exacts | P50 | P95 | Mémoire modèle* |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Whisper Base | 50,00 % | 47,50 % | 52,50 % | 43,29 % | 50 % | 236 ms | 344 ms | ~482 Mo |
| Whisper Small | **43,75 %** | **42,50 %** | **45,00 %** | **34,15 %** | **75 %** | 541 ms | 625 ms | ~1,75 Go |

\* Delta RSS mesuré dans un processus isolé ; ce n'est pas une mesure GPU.

Whisper Small est retenu parce que l'exactitude des codes et le CER arabe sont
prioritaires sur les 300–400 ms économisés par Base. Toutefois, 75 % de codes
exacts reste insuffisant pour déclencher aveuglément une procédure critique.
Un code issu de l'audio doit être affiché et confirmé par le commerçant, ou
recoupé avec l'image/une seconde saisie, avant une action irréversible.

Le corpus est synthétique : ces chiffres justifient Small contre Base dans un
test contrôlé, mais pas une performance réelle. La validation finale nécessite
20–50 audios de commerçants, plusieurs voix, Darija naturel, bruit de commerce,
débit rapide et vérité terrain validée.

## Fichiers de preuve

- `results/vision-compare-5x-20260817.json` : 70 classifications brutes.
- `results/vision-gemma-guarded-pipeline-20260817.json` : pipeline final 7/7.
- `data/vision_public.jsonl` : annotations, sources et licences.
- `data/vision_commons.jsonl` et `data/vision_commons/` : 22 images web,
  annotations, auteurs et licences.
- `data/vision_synthetic.jsonl` et `data/vision_synthetic/` : 4 images
  difficiles générées.
- `results/vision-gemma-web-hardened-20260817.json` et
  `results/vision-gemma-synthetic-hardened-20260817.json` : campagne étendue.
- `results/vision-commons-contact-sheet.jpg` : planche de contrôle visuel.
- `collect_vision_commons.py` : collecte Wikimedia reproductible.
- `data/ocr_synthetic.jsonl` et `data/ocr_synthetic/` : corpus OCR contrôlé.
- `results/ocr-tesseract-synthetic-20260817.json` : sorties OCR cas par cas.
- `generate_ocr_corpus.py` et `ocr.py` : génération et évaluation OCR.
- `results/audio-base-isolated-20260817.json` et
  `results/audio-small-isolated-20260817.json` : résultats audio isolés.
- `data/audio_synthetic.jsonl` : transcriptions et codes attendus.
- `vision_compare.py`, `audio_compare.py` et
  `generate_synthetic_audio.sh` : reproduction.
