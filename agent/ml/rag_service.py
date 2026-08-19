"""
RAG Service — Qdrant persistant (disque) + multilingual sentence embeddings.

Porté depuis tpe-support-agent (v1) pour rendre v2 indépendant (voir
ml_service.py pour le contexte du portage). Seul changement : l'import de
la base de connaissance pointe vers agent.ml.kb_documents (copie locale)
au lieu de app.data.kb_documents (v1).

At startup : indexes KB documents if collection is absent or stale.
At query time : retrieves the top-k most relevant documents and returns
                a formatted fix message in the requested language.

Qdrant Server is used when QDRANT_URL is configured. The embedded on-disk
mode remains available for single-process development.
"""

from __future__ import annotations

import atexit
import re
import threading
from pathlib import Path
from typing import Optional

from agent.core.config import settings

# Lazy imports (heavy — loaded only when first used)
_qdrant        = None
_encoder       = None
_indexed       = False
_lock          = threading.Lock()
_client_lock   = threading.Lock()

COLLECTION     = "tpe_kb"
EMBED_MODEL    = "paraphrase-multilingual-MiniLM-L12-v2"  # 50MB, handles FR/AR/EN/Darija
TOP_K          = 3
MIN_SCORE      = 0.50   # minimum cosine similarity to be considered relevant

# agent/ml/rag_service.py → v2 root (même profondeur que app/services/rag_service.py → v1 root)
_STORAGE_PATH  = str(Path(__file__).resolve().parents[2] / "qdrant_storage")

_ROUTE_HINTS = [
    (re.compile(r"\bethernet\b|\bc[âa]ble r[ée]seau\b", re.I), "conn_eth"),
    (re.compile(r"\bwi[ -]?fi\b|\brouteur\b", re.I), "conn_wifi"),
    (re.compile(r"\bsoft\s?pos\b|tap to phone", re.I), "softpos_general"),
    (re.compile(r"\bqr\s?(?:code|paiement|payment)?\b", re.I), "qr_payment_general"),
    (re.compile(r"webhook|callback", re.I), "ecommerce_webhook_auth"),
    # Observé en réel : "problème d'alimentation" n'atteignait jamais
    # hw_screen (qui documente pourtant exactement ce symptôme — "Terminal
    # mort batterie déchargée alimentation") car le mot "alimentation" seul,
    # noyé dans une requête polluée par un intent mal classé ("transaction"
    # au lieu de "hardware" — même limite de fiabilité que le classifieur ML
    # observée ailleurs, ex. "robe" classé "hardware" à 99,9%), ne dépassait
    # pas MIN_SCORE. Route déterministe directe, même famille que
    # Ethernet/WiFi ci-dessus.
    (re.compile(r"\balimentation\b|\bmise sous tension\b|\bne s.allume (?:plus|pas)\b", re.I), "hw_screen"),
    # Observé en réel : "les étapes à renouveler le papier dans mon TPE" —
    # demande directe de consommable — n'atteignait pas hw_paper_empty (qui
    # documente pourtant explicitement needs_ticket=False : le rouleau
    # papier thermique 57mm s'achète en fourniture de bureau, ce n'est PAS
    # un ticket LanaCash) car les tags KB ("papier fini", "rouleau vide")
    # ne couvrent pas la formulation "renouveler" — score sémantique
    # insuffisant. Sans kb_fix, le LLM n'a aucun signal déterministe et
    # demande une clarification inutile au lieu de guider le commerçant.
    # Route directe sur "papier"/"rouleau" (contexte TPE déjà garanti par
    # le reste du pipeline).
    (re.compile(r"\bpapier\b|\brouleau\b", re.I), "hw_paper_empty"),
]


def close_client() -> None:
    """Close Qdrant before Python tears down its import machinery."""
    global _qdrant, _indexed
    client, _qdrant = _qdrant, None
    _indexed = False
    if client is not None:
        try:
            client.close()
        except Exception:
            pass


atexit.register(close_client)


def _get_client():
    global _qdrant
    if _qdrant is None:
        with _client_lock:
            if _qdrant is None:  # double-checked locking — un seul thread crée le client
                from qdrant_client import QdrantClient
                if settings.qdrant_url:
                    _qdrant = QdrantClient(
                        url=settings.qdrant_url,
                        api_key=settings.qdrant_api_key,
                        timeout=10,
                    )
                    print(f"[RAG] Qdrant server: {settings.qdrant_url}")
                else:
                    _qdrant = QdrantClient(path=_STORAGE_PATH)
                    print(f"[RAG] Qdrant local storage: {_STORAGE_PATH}")
    return _qdrant


def _get_encoder():
    global _encoder
    if _encoder is None:
        import logging
        import os
        os.environ.setdefault("HF_HUB_DISABLE_IMPLICIT_TOKEN", "1")
        logging.getLogger("huggingface_hub").setLevel(logging.ERROR)
        from sentence_transformers import SentenceTransformer
        _encoder = SentenceTransformer(EMBED_MODEL)
        print(f"[RAG] Encoder loaded: {EMBED_MODEL}")
    return _encoder


def _embed(texts: list[str]) -> list[list[float]]:
    return _get_encoder().encode(texts, normalize_embeddings=True).tolist()


def build_index() -> None:
    """Index all KB documents into Qdrant. Skips rebuild if already up-to-date."""
    global _indexed
    with _lock:
        if _indexed:
            return
        import hashlib
        import json

        from qdrant_client.models import Distance, PointStruct, VectorParams

        from agent.ml.kb_documents import KB_DOCS

        kb_version = hashlib.sha256(
            json.dumps(KB_DOCS, ensure_ascii=False, sort_keys=True).encode("utf-8")
        ).hexdigest()

        client = _get_client()

        # Skip rebuild only if both the document count and content hash match.
        if client.collection_exists(COLLECTION):
            count = client.count(COLLECTION).count
            existing, _ = client.scroll(
                collection_name=COLLECTION,
                limit=1,
                with_payload=["kb_version"],
                with_vectors=False,
            )
            existing_version = existing[0].payload.get("kb_version") if existing else None
            if count == len(KB_DOCS) and existing_version == kb_version:
                _indexed = True
                print(f"[RAG] Reusing existing index ({count} docs, version {kb_version[:8]})")
                return
            # KB changed — rebuild
            client.delete_collection(COLLECTION)

        # Create collection
        dim = len(_embed(["test"])[0])
        client.create_collection(
            collection_name=COLLECTION,
            vectors_config=VectorParams(size=dim, distance=Distance.COSINE),
        )

        # Build points
        points = []
        for i, doc in enumerate(KB_DOCS):
            vec = _embed([doc["text"]])[0]
            points.append(PointStruct(
                id=i,
                vector=vec,
                payload={
                    "id":           doc["id"],
                    "type":         doc["type"],
                    "code":         doc.get("code"),
                    "intent":       doc.get("intent"),
                    "tags":         doc.get("tags", []),
                    "fix_fr":       doc.get("fix_fr", ""),
                    "fix_franco":   doc.get("fix_franco", ""),
                    "fix_darija":   doc.get("fix_darija", ""),
                    "fix_ar":       doc.get("fix_ar", ""),
                    "fix_en":       doc.get("fix_en", ""),
                    "can_self_fix": doc.get("can_self_fix", True),
                    "needs_ticket": doc.get("needs_ticket", False),
                    "priority":     doc.get("priority", "medium"),
                    "channel":      doc.get("channel", "physical_tpe"),
                    "domain":       doc.get("domain", "payment_support"),
                    "kb_version":   kb_version,
                },
            ))

        client.upsert(collection_name=COLLECTION, points=points)
        _indexed = True
        print(f"[RAG] Indexed {len(points)} documents into '{COLLECTION}'")


def retrieve(
    query: str,
    error_code: Optional[str] = None,
    connection_type: Optional[str] = None,
    intent: Optional[str] = None,
    top_k: int = TOP_K,
) -> list[dict]:
    """
    Retrieve the most relevant KB documents for a given query.
    Boosts results that match error_code or connection_type metadata.
    Returns list of payloads sorted by relevance.
    """
    if not _indexed:
        build_index()

    from qdrant_client.models import FieldCondition, Filter, MatchValue

    vec = _embed([query])[0]

    # Metadata pre-filter: exact business identifiers take precedence over
    # semantic proximity. This prevents "Ethernet" from retrieving a generic
    # SIM/Wi-Fi article and an exact code from being discarded by a cosine
    # threshold designed for free-text symptoms.
    query_filter = None
    exact_filter = False
    if error_code:
        query_filter = Filter(
            must=[FieldCondition(key="code", match=MatchValue(value=error_code))]
        )
        exact_filter = True
    else:
        hinted_doc_id = next(
            (doc_id for pattern, doc_id in _ROUTE_HINTS if pattern.search(query)),
            None,
        )
        if hinted_doc_id:
            query_filter = Filter(
                must=[FieldCondition(key="id", match=MatchValue(value=hinted_doc_id))]
            )
            exact_filter = True

    def _search(flt=None):
        return _get_client().query_points(
            collection_name=COLLECTION,
            query=vec,
            query_filter=flt,
            limit=top_k,
            score_threshold=None if flt is not None and exact_filter else MIN_SCORE,
            with_payload=True,
        ).points

    results = _search(query_filter)

    # Fallback: drop the code filter if no results
    if not results and query_filter:
        results = _search(None)

    return [{"score": r.score, **r.payload} for r in results]


def raw_top_score(query: str) -> float:
    """Score de similarité cosinus du document KB le plus proche, SANS le
    filtre MIN_SCORE — contrairement à retrieve(), qui ne renvoie rien
    en-dessous de ce seuil. Utilisé pour la détection hors-sujet
    (agent/tools/topic_relevance_tool.py) : un score très bas indique que le
    message est sémantiquement loin de tout ce que le KB documente, signal
    utile même quand aucun match "exploitable" (>= MIN_SCORE) n'existe.
    0.0 si le KB est vide ou en cas d'erreur (fail-permissif : ne bloque
    jamais un commerçant à cause d'une panne Qdrant côté appelant)."""
    if not _indexed:
        build_index()
    try:
        vec = _embed([query])[0]
        points = _get_client().query_points(
            collection_name=COLLECTION,
            query=vec,
            limit=1,
            with_payload=False,
        ).points
        return points[0].score if points else 0.0
    except Exception:
        return 0.0


def get_fix_rag(
    lang: str,
    error_code: Optional[str] = None,
    connection_type: Optional[str] = None,
    tpe_model: Optional[str] = None,
    merchant_name: Optional[str] = None,
    intent: Optional[str] = None,
    image_context: Optional[str] = None,
    symptom_text: Optional[str] = None,
) -> Optional[str]:
    """
    Main entry point for the agent.
    Returns a fully-formatted multilingual fix message, or None if no relevant doc found.
    """
    if not _indexed:
        build_index()

    # Build a rich query combining all known context
    parts = []
    if error_code:
        parts.append(f"erreur {error_code} error code {error_code}")
    if connection_type:
        parts.append(f"connexion {connection_type} connection")
    if intent:
        parts.append(intent)
    if tpe_model:
        parts.append(f"terminal {tpe_model}")
    # Image context from the configured vision model — most informative signal
    if image_context and not image_context.startswith('[Photo reçue'):
        parts.append(image_context[:200])
    # Symptom text — user's own description of the problem
    if symptom_text and not image_context:
        parts.append(symptom_text[:150])
    if not parts:
        return None

    query = " ".join(parts)

    docs = retrieve(query, error_code=error_code, connection_type=connection_type, intent=intent)
    if not docs:
        return None

    best = docs[0]

    # Pick fix in the right language
    fix_key = f"fix_{lang}" if lang in ("fr", "franco", "darija", "ar", "en") else "fix_fr"
    fix_text = best.get(fix_key) or best.get("fix_fr", "")
    if not fix_text:
        return None

    # Personalise the preamble
    device = f"votre **{tpe_model}**" if tpe_model else "votre TPE"
    who    = f"{merchant_name}, " if merchant_name else ""

    _preambles = {
        "fr":     f"{who}voici ce que je recommande pour {device} :\n\n",
        "franco": f"{who}hak chno nwS7ek tdir m3a {device} :\n\n",
        "darija": f"هاك اللي نوصيك بيه مع {device} :\n\n",
        "ar":     f"إليك ما أنصح به بخصوص {device} :\n\n",
        "en":     f"{who}here's what I recommend for {device}:\n\n",
    }
    _follow_ups = {
        "fr":     "\n\n❓ Est-ce que ces étapes ont résolu le problème ?",
        "franco": "\n\n❓ Wash had lkhtawat 7lat lmochkil?",
        "darija": "\n\n❓ واش هاد الخطوات حلات المشكل؟",
        "ar":     "\n\n❓ هل أدت هذه الخطوات إلى حل المشكلة؟",
        "en":     "\n\n❓ Did these steps fix the problem?",
    }

    preamble  = _preambles.get(lang, _preambles["fr"])
    follow_up = _follow_ups.get(lang, _follow_ups["fr"])

    return preamble + fix_text + follow_up


def warm_up() -> None:
    """Pre-load encoder and index in background at startup."""
    import logging as _log
    import threading
    def _run():
        build_index()
        try:
            client = _get_client()
            if not client.collection_exists(COLLECTION):
                _log.getLogger(__name__).warning("[RAG] Collection absent après warm_up — RAG désactivé")
            elif client.count(COLLECTION).count == 0:
                _log.getLogger(__name__).warning("[RAG] Index vide après warm_up — vérifier KB_DOCS")
        except Exception as e:
            _log.getLogger(__name__).warning(f"[RAG] Health check failed: {e}")
    threading.Thread(target=_run, daemon=True).start()
