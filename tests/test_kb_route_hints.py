"""
_ROUTE_HINTS (agent/ml/rag_service.py) : routage déterministe direct vers un
article KB précis pour des formulations dont le score sémantique n'atteint
pas MIN_SCORE malgré un article pertinent existant. Deux cas observés en
réel ce soir, en plus d'Ethernet/WiFi/SoftPOS/QR/webhook déjà couverts :

- "problème d'alimentation" n'atteignait jamais hw_screen (qui documente
  pourtant "Terminal mort batterie déchargée alimentation") — sans kb_fix,
  qwen2.5 escaladait directement au 1er tour en fabriquant que des étapes
  avaient déjà été tentées (voir test_premature_escalation_gate.py).
- "les étapes à renouveler le papier" n'atteignait jamais hw_paper_empty
  (needs_ticket=False : le rouleau s'achète en fourniture de bureau, ce
  n'est pas un ticket LanaCash) — sans kb_fix, le LLM demandait une
  clarification inutile au lieu de guider le commerçant.

Ces tests exercent UNIQUEMENT les regex de _ROUTE_HINTS (pas Qdrant) :
importer/interroger le vrai index embarqué depuis pytest entre en conflit
avec le lock exclusif que tient le serveur uvicorn --reload lancé en
parallèle pour la vérification manuelle (RuntimeError "already accessed by
another instance of Qdrant client") — flaky selon le timing, pas une vraie
régression. Voir tests/test_rag_code_confirmation.py pour le même principe
de mock déjà appliqué ailleurs dans la suite.
"""
from __future__ import annotations

from agent.ml.rag_service import _ROUTE_HINTS


def _routed_doc_id(query: str) -> str | None:
    return next((doc_id for pattern, doc_id in _ROUTE_HINTS if pattern.search(query)), None)


def test_alimentation_routes_to_hw_screen():
    assert _routed_doc_id("probleme d alimentation") == "hw_screen"
    assert _routed_doc_id("mise sous tension impossible") == "hw_screen"
    assert _routed_doc_id("le TPE ne s'allume plus") == "hw_screen"


def test_papier_routes_to_hw_paper_empty():
    assert _routed_doc_id("les etape a renouveller le papier dans mon tpe") == "hw_paper_empty"
    assert _routed_doc_id("il me faut un nouveau rouleau") == "hw_paper_empty"


def test_alimentation_hint_does_not_shadow_ethernet_or_wifi_hints():
    """Regression check : le nouvel ajout ne doit pas capter des requetes
    deja couvertes par des hints existants plus specifiques."""
    assert _routed_doc_id("cable ethernet debranche") == "conn_eth"
    assert _routed_doc_id("wifi ne se connecte plus") == "conn_wifi"
