import logging
import time
from typing import Dict, Any, List

from langgraph.graph import StateGraph, END
from app.agent.state import AgentState
from app.agent.nodes import (
    router_node,
    inventory_node,
    gst_node,
    calculator_node,
    answer_node,
    guard_node
)

logger = logging.getLogger("gst_assistant.graph")

# Build the LangGraph StateGraph
workflow = StateGraph(AgentState)

# Add Nodes
workflow.add_node("router", router_node)
workflow.add_node("inventory", inventory_node)
workflow.add_node("gst", gst_node)
workflow.add_node("calculator", calculator_node)
workflow.add_node("answer", answer_node)
workflow.add_node("guard", guard_node)

# Routing condition
def route_decision(state: AgentState) -> str:
    route = state.get("route", "out_of_scope")
    if route == "inventory":
        return "inventory"
    elif route == "gst":
        return "gst"
    elif route == "combined":
        return "combined"
    return "out_of_scope"

workflow.set_entry_point("router")

workflow.add_conditional_edges(
    "router",
    route_decision,
    {
        "inventory": "inventory",
        "gst": "gst",
        "combined": "inventory",
        "out_of_scope": "answer"
    }
)

def after_inventory(state: AgentState) -> str:
    if state.get("route") == "combined":
        return "gst"
    return "answer"

workflow.add_conditional_edges(
    "inventory",
    after_inventory,
    {
        "gst": "gst",
        "answer": "answer"
    }
)

def after_gst(state: AgentState) -> str:
    if state.get("route") == "combined":
        return "calculator"
    return "answer"

workflow.add_conditional_edges(
    "gst",
    after_gst,
    {
        "calculator": "calculator",
        "answer": "answer"
    }
)

workflow.add_edge("calculator", "answer")
workflow.add_edge("answer", "guard")
workflow.add_edge("guard", END)

# Compile graph
app_graph = workflow.compile()


def run_agent(session_id: str, message: str, message_history: List[Dict[str, str]] = None) -> Dict[str, Any]:
    """
    Executes the agent workflow for a user message, measuring execution latency.
    Returns:
        Dict with answer, citations, tools_used, latency_ms, route.
    """
    start_time = time.time()
    initial_state: AgentState = {
        "session_id": session_id,
        "user_query": message,
        "messages": message_history or [],
        "route": "out_of_scope",
        "inventory_results": [],
        "gst_chunks": [],
        "calc_results": {},
        "final_answer": "",
        "citations": [],
        "tools_used": [],
        "guard_passed": False,
        "needs_clarification": False,
        "clarification_prompt": None
    }

    try:
        final_state = app_graph.invoke(initial_state)
    except Exception as e:
        logger.error(f"LangGraph execution exception: {e}. Executing sequential fallback pipeline.", exc_info=True)
        # Sequential node fallback with per-node error handling
        state = dict(initial_state)
        try:
            state.update(router_node(state))
        except Exception as e:
            logger.error(f"router_node failed: {e}")
            state["route"] = "out_of_scope"
            state["final_answer"] = "I encountered an error processing your request. Please try again."

        route = state.get("route", "out_of_scope")

        try:
            if route == "inventory":
                state.update(inventory_node(state))
            elif route == "gst":
                state.update(gst_node(state))
            elif route == "combined":
                state.update(inventory_node(state))
                state.update(gst_node(state))
                state.update(calculator_node(state))
        except Exception as e:
            logger.error(f"Node execution failed for route={route}: {e}")
            if "final_answer" not in state or not state.get("final_answer"):
                state["final_answer"] = "I encountered an error while retrieving information. Please try again."

        try:
            state.update(answer_node(state))
        except Exception as e:
            logger.error(f"answer_node failed: {e}")
            if not state.get("final_answer"):
                state["final_answer"] = "I could not formulate an answer for this query."

        try:
            state.update(guard_node(state))
        except Exception as e:
            logger.error(f"guard_node failed: {e}")

        final_state = state

    latency_ms = int((time.time() - start_time) * 1000)

    return {
        "answer": final_state.get("final_answer", "No response could be generated."),
        "citations": final_state.get("citations", []),
        "tools_used": final_state.get("tools_used", []),
        "latency_ms": latency_ms,
        "route": final_state.get("route", "unknown")
    }
