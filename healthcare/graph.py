"""LangGraph wiring: triage routes each message to exactly one specialist agent."""

from typing import TypedDict

from langchain_core.messages import AIMessage, HumanMessage
from langgraph.graph import END, StateGraph

from healthcare.nodes import (
    emergency_node,
    general_node,
    lifestyle_node,
    report_node,
    research_node,
    route,
    triage_node,
)

AGENTS = {
    "emergency": emergency_node,
    "research": research_node,
    "lifestyle": lifestyle_node,
    "report": report_node,
    "general": general_node,
}


class HealthCareState(TypedDict, total=False):
    message: str          # the user's current message
    history: list         # previous turns as LangChain messages
    last_intent: str      # intent of the previous turn (for follow-ups)
    report: dict          # uploaded report: {"filename", "text", "vitals", "note"}
    intent: str
    response: str


def create_graph():
    graph = StateGraph(HealthCareState)
    graph.add_node("triage", triage_node)
    for name, node in AGENTS.items():
        graph.add_node(name, node)
        graph.add_edge(name, END)
    graph.set_entry_point("triage")
    graph.add_conditional_edges("triage", route, {name: name for name in AGENTS})
    return graph.compile()


APP_GRAPH = create_graph()


def to_messages(history: list[dict] | None) -> list:
    """Convert stored turns ({"message", "response"}) into alternating chat messages."""
    messages = []
    for turn in history or []:
        user_text = (turn.get("message") or "").strip()
        ai_text = (turn.get("response") or "").strip()
        if user_text:
            messages.append(HumanMessage(content=user_text))
        if ai_text:
            messages.append(AIMessage(content=ai_text))
    return messages


def chat(message: str, history: list[dict] | None = None, last_intent: str | None = None,
         report: dict | None = None) -> dict:
    """Run one turn. Returns {"response": str, "intent": str}."""
    state = {"message": message, "history": to_messages(history), "last_intent": last_intent or ""}
    if report:
        state["report"] = report
    try:
        result = APP_GRAPH.invoke(state)
        return {
            "response": result.get("response") or "Sorry, I could not process that. Please try again.",
            "intent": result.get("intent") or "general",
        }
    except Exception:
        import traceback
        traceback.print_exc()
        return {"response": "⚠️ Something went wrong while answering. Please try again.", "intent": "error"}
