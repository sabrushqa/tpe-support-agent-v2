"""
Service ML — Intent classification + spaCy NER.

Porté depuis tpe-support-agent (v1) pour rendre v2 indépendant : plus de
sys.path vers v1 (voir ancien agent/core/legacy_bridge.py, supprimé).
Seul changement fonctionnel : les chemins de modèles sont résolus depuis
l'emplacement de CE fichier (Path(__file__)) au lieu du CWD du process —
v1 dépendait du dossier de lancement (`models/...` relatif au CWD), ce qui
imposait de lancer uvicorn depuis le dossier v1. Ici, ça marche quel que
soit le répertoire depuis lequel v2 est démarré.

Priority order for intent model:
  1. DarijaBERT fine-tuned  (models/darija_intent_classifier/final)  ← new
  2. XLM-RoBERTa fine-tuned (models/intent_classifier/final)         ← existing fallback
  3. Rule-based fallback     → "unknown", conf 0.0
"""

from pathlib import Path

import spacy
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

# ── Model paths (priority order) — absolus, ancrés sur la racine v2 ─────────
_V2_ROOT = Path(__file__).resolve().parents[2]  # agent/ml/ml_service.py → v2 root

DARIJA_MODEL_PATH  = _V2_ROOT / "models" / "darija_intent_classifier" / "final"   # DarijaBERT (new)
INTENT_MODEL_PATH  = _V2_ROOT / "models" / "intent_classifier" / "final"          # XLM-RoBERTa (existing)
NER_MODEL_PATH      = _V2_ROOT / "models" / "ner_tpe" / "best"

LABELS  = ["connectivity", "transaction", "hardware", "software", "network", "unknown"]
MAX_LEN = 128

_intent_model     = None
_intent_tokenizer = None
_intent_model_name = None   # for logging
_ner_model        = None
_device           = None


def _get_device() -> str:
    global _device
    if _device is None:
        if torch.backends.mps.is_available():
            _device = "mps"
        elif torch.cuda.is_available():
            _device = "cuda"
        else:
            _device = "cpu"
    return _device


def load_intent_model() -> bool:
    global _intent_model, _intent_tokenizer, _intent_model_name

    if _intent_model is not None:
        return True

    # Try DarijaBERT first
    for path, name in [
        (DARIJA_MODEL_PATH, "DarijaBERT"),
        (INTENT_MODEL_PATH, "XLM-RoBERTa"),
    ]:
        if path.exists():
            # Le chemin est local, vérifié ci-dessus ; aucun téléchargement
            # Hugging Face non épinglé n'est effectué ici.
            _intent_tokenizer = AutoTokenizer.from_pretrained(  # nosec B615
                str(path), local_files_only=True
            )
            _intent_model = AutoModelForSequenceClassification.from_pretrained(
                str(path), local_files_only=True  # nosec B615
            ).to(_get_device())
            _intent_model.eval()
            _intent_model_name = name
            print(f"[ML] Intent model loaded: {name} from {path}")
            return True

    print("[ML] No intent model found — using rule-based fallback")
    return False


def load_ner_model() -> bool:
    global _ner_model
    if _ner_model is None:
        if not NER_MODEL_PATH.exists():
            return False
        _ner_model = spacy.load(str(NER_MODEL_PATH))
        print(f"[ML] spaCy NER loaded: {NER_MODEL_PATH}")
    return True


def classify_intent(text: str) -> tuple[str, float]:
    """Returns (label, confidence). Falls back to 'unknown' if no model."""
    if not load_intent_model():
        return "unknown", 0.0

    enc = _intent_tokenizer(
        text, return_tensors="pt", truncation=True, max_length=MAX_LEN, padding=True
    )
    enc = {k: v.to(_get_device()) for k, v in enc.items()}

    with torch.no_grad():
        out = _intent_model(**enc)

    proba   = torch.softmax(out.logits, dim=-1)[0]
    pred_id = proba.argmax().item()
    return LABELS[pred_id], round(proba[pred_id].item(), 3)


def extract_entities(text: str) -> dict:
    """
    spaCy NER — extracts TPE entities.
    Labels: TPE_MODEL, ERROR_CODE, OPERATOR, DURATION, CONNECTION, LOCATION
    Returns lowercase-keyed dict matching session info keys.
    """
    if not load_ner_model():
        return {}

    doc = _ner_model(text)
    entities: dict[str, str] = {}
    _mapping = {
        "tpe_model":  "tpe_model",
        "error_code": "error_code",
        "operator":   "operator",
        "duration":   "duration",
        "connection": "connection",
        "location":   "location",
    }
    for ent in doc.ents:
        key = _mapping.get(ent.label_.lower())
        if key and ent.text.strip() and key not in entities:
            entities[key] = ent.text.strip()

    return entities


def analyze(text: str) -> dict:
    """Full pipeline: intent + NER entities in one call."""
    intent, confidence = classify_intent(text)
    entities = extract_entities(text)
    return {"intent": intent, "confidence": confidence, "entities": entities}


def active_model_name() -> str:
    """Returns which intent model is currently loaded."""
    load_intent_model()
    return _intent_model_name or "none"
