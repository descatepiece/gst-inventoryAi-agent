from typing import List, Dict, Any, Optional, Literal
from typing_extensions import TypedDict


class AgentState(TypedDict):
    """
    LangGraph agent workflow state (TRD 5.2).
    Maintains message history, classified route, intermediate tool outputs,
    citations, and guard check status.
    """
    session_id: str
    user_query: str
    messages: List[Dict[str, str]]
    route: Literal["inventory", "gst", "combined", "out_of_scope"]
    inventory_results: List[Dict[str, Any]]
    gst_chunks: List[Dict[str, Any]]
    calc_results: Dict[str, Any]
    final_answer: str
    citations: List[Dict[str, Any]]
    tools_used: List[str]
    guard_passed: bool
    needs_clarification: bool
    clarification_prompt: Optional[str]
