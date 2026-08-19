"""
Outil : recherche RAG (Qdrant, moteur porté depuis v1 — agent/ml/rag_service.py).

Normalisation-pivot : le darija/franco est mal représenté par l'embedding
multilingue formel (paraphrase-multilingual-MiniLM-L12-v2). On tente donc
la recherche telle quelle, et si aucun résultat n'atteint MIN_SCORE, on
retente avec une requête reformulée en français simple (fallback pivot).
Voir agent/tools/pivot.py pour la reformulation.

Garde-fou anti-hallucination (code precis mentionne) :
rag_service.retrieve() essaie d'abord un filtre EXACT sur le champ "code" du
document, mais si rien ne matche, il retombe SILENCIEUSEMENT sur une
recherche semantique sans filtre — et peut renvoyer un article qui documente
un AUTRE code, juste parce qu'il est semantiquement proche ("erreur", "TPE").
Observe en reel : "erreur code 9019" (code absent du KB, qui ne connait que
des codes a 2 chiffres) -> article "probleme de bloc PIN" recupere via ce
fallback, presente comme si c'etait LE diagnostic du code 9019, alors qu'il
ne documente en realite rien a son sujet. On verifie donc nous-memes que
l'article retourne est bien tagge pour CE code avant de le considerer comme
un match fiable — sinon search_kb renvoie None, et
nodes.py::decide_and_respond_node donne une reponse generique sure plutot
que de laisser le LLM "confirmer" un diagnostic non verifie.
"""
from __future__ import annotations

from agent.ml import rag_service as legacy_rag_service
from agent.tools.pivot import to_pivot_french


def _has_confirmed_code_match(query: str, error_code: str, intent: str | None) -> bool:
    """True seulement si le KB contient reellement un article tagge pour CE
    code precis — pas juste un match semantique large sur des termes
    generiques comme "erreur"/"TPE"."""
    parts = [f"erreur {error_code} error code {error_code}"]
    if intent:
        parts.append(intent)
    try:
        docs = legacy_rag_service.retrieve(" ".join(parts), error_code=error_code, intent=intent)
    except Exception:
        # Echec technique (Qdrant down, etc.) : ne pas faire confiance a un
        # match qu'on n'a pas pu verifier — fail-safe, pas fail-permissif.
        return False
    return bool(docs) and docs[0].get("code") == error_code


def search_kb(
    query: str,
    language: str,
    error_code: str | None = None,
    intent: str | None = None,
) -> str | None:
    """
    Retourne un message de fix déjà formaté (multilingue) si un document
    pertinent est trouvé, sinon None (MIN_SCORE côté v1, ou code mentionné
    sans article confirmé pour ce code précis — voir _has_confirmed_code_match).
    """
    if error_code and not _has_confirmed_code_match(query, error_code, intent):
        return None

    result = legacy_rag_service.get_fix_rag(
        lang=language, error_code=error_code, intent=intent, symptom_text=query,
    )
    if result:
        return result

    if language in ("darija", "franco"):
        pivot_query = to_pivot_french(query)
        if pivot_query != query:
            result = legacy_rag_service.get_fix_rag(
                lang=language, error_code=error_code, intent=intent, symptom_text=pivot_query,
            )

    return result


def search_kb_priority(
    query: str,
    error_code: str | None = None,
    intent: str | None = None,
) -> dict:
    """
    Métadonnées (can_self_fix / needs_ticket) du document KB le plus proche —
    chaque article du KB les déclare explicitement (voir kb_documents.py),
    mais elles n'étaient jusqu'ici jamais exploitées dans la décision
    d'escalade : decide_and_respond_node s'appuyait uniquement sur le prompt
    système ("demande directe" vs "problème à diagnostiquer"), fragile comme
    partout ailleurs avec qwen2.5. {"can_self_fix": None, "needs_ticket":
    None} si aucun document trouvé ou en cas d'erreur — None (pas
    True/False) signale explicitement "inconnu", pour ne jamais appliquer à
    tort une règle stricte faute de donnée fiable (voir l'appelant dans
    nodes.py, qui retombe alors sur le comportement précédent)."""
    parts = []
    if error_code:
        parts.append(f"erreur {error_code} error code {error_code}")
    if intent:
        parts.append(intent)
    parts.append(query)
    try:
        docs = legacy_rag_service.retrieve(" ".join(parts), error_code=error_code, intent=intent)
    except Exception:
        return {"can_self_fix": None, "needs_ticket": None}
    if not docs:
        return {"can_self_fix": None, "needs_ticket": None}
    best = docs[0]
    return {"can_self_fix": best.get("can_self_fix"), "needs_ticket": best.get("needs_ticket")}
