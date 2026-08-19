from __future__ import annotations

from typing import Optional, TypedDict


class AgentState(TypedDict, total=False):
    session_id: str
    merchant_id: Optional[str]

    raw_text: str
    language: str            # fr | ar | darija | franco | en
    error_code: Optional[str]

    intent: Optional[str]
    confidence: float
    entities: dict

    kb_fix: Optional[str]    # réponse RAG, si trouvée
    # Métadonnées du document KB le plus proche (voir agent/ml/kb_documents.py),
    # None si aucun document trouvé/erreur — distinct de False, voir
    # nodes.py::decide_and_respond_node (filet escalade). can_self_fix=False
    # signale une procédure sans étape d'auto-dépannage possible (alerte,
    # renvoi vers une autre entité) ; needs_ticket=False signale un cas où
    # même un problème persistant ne justifie PAS de ticket LanaCash (ex.
    # carte refusée par la banque du client — pas un problème TPE).
    kb_can_self_fix: Optional[bool]
    kb_needs_ticket: Optional[bool]
    response: str            # texte final renvoyé à l'utilisateur

    # Rempli depuis session["collected_info"] (portail marchand, choix
    # explicite du TPE par le commerçant avant le 1er message — voir
    # orchestrator.py::_build_device_context). Injecte dans le prompt
    # systeme du noeud agentic pour reduire l'hallucination : le LLM n'a
    # plus besoin de deviner/demander le modele ou l'emplacement du TPE, ni
    # d'halluciner un contexte e-commerce inexistant.
    device_context: Optional[str]

    # Repli texte requêtable pour "tous les tickets du TPE X" quand le TPE
    # choisi côté portail n'a pas de ligne dans la table locale `tpe`
    # (TPE Oracle, flux BOA principal) — voir tools/ticket_tool.py et
    # ChatbotReclamationController.java::tpeReference côté demo.
    tpe_reference: Optional[str]

    should_create_ticket: bool
    ticket: Optional[dict]
    # Résumé technique destiné au ticket (create_ticket_node), distinct du
    # texte affiché au commerçant (`response`) — voir
    # nodes.py::_build_forced_escalation_summary. Absent quand le résumé du
    # tool-calling LLM (déjà rédigé de façon neutre/descriptive) convient
    # aussi bien pour l'affichage que pour le ticket : create_ticket_node
    # retombe alors sur `response`.
    ticket_summary: Optional[str]

    turns_without_resolution: int
    history: list[dict]      # [{"role": "user"|"assistant", "text": "..."}] — court terme, via Redis
