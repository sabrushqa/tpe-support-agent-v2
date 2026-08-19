from __future__ import annotations

from langgraph.graph import END, StateGraph

from agent.graph.nodes import (
    classify_intent_node,
    create_ticket_node,
    decide_and_respond_node,
    retrieve_kb_node,
)
from agent.graph.state import AgentState


def _route_after_decision(state: AgentState) -> str:
    return "create_ticket" if state.get("should_create_ticket") else END


def build_graph():
    graph = StateGraph(AgentState)

    graph.add_node("classify_intent", classify_intent_node)
    graph.add_node("retrieve_kb", retrieve_kb_node)
    graph.add_node("decide_and_respond", decide_and_respond_node)
    graph.add_node("create_ticket", create_ticket_node)

    graph.set_entry_point("classify_intent")
    graph.add_edge("classify_intent", "retrieve_kb")
    graph.add_edge("retrieve_kb", "decide_and_respond")
    graph.add_conditional_edges(
        "decide_and_respond",
        _route_after_decision,
        {"create_ticket": "create_ticket", END: END},
    )
    graph.add_edge("create_ticket", END)

    return graph.compile()


compiled_graph = build_graph()
