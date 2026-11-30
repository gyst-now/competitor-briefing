from pathlib import Path

from langgraph.graph import END, StateGraph

from research.nodes import compile_node, discover_node, extract_node, gather_node, save_node
from research.state import ResearchState


def route_after_discover(state: ResearchState) -> str:
    if state.get("status") != "running" or not state.get("competitors"):
        return END
    return "gather"


def build_graph(deps, checkpointer=None, briefs_dir: Path | None = None):
    folder = briefs_dir or Path("briefs")
    graph = StateGraph(ResearchState)
    graph.add_node("discover", lambda state: discover_node(state, deps))
    graph.add_node("gather", lambda state: gather_node(state, deps))
    graph.add_node("extract", lambda state: extract_node(state, deps))
    graph.add_node("compile", compile_node)
    graph.add_node("save", lambda state: save_node(state, folder))
    graph.set_entry_point("discover")
    graph.add_conditional_edges("discover", route_after_discover, {"gather": "gather", END: END})
    graph.add_edge("gather", "extract")
    graph.add_edge("extract", "compile")
    graph.add_edge("compile", "save")
    graph.add_edge("save", END)
    return graph.compile(checkpointer=checkpointer, interrupt_before=["save"])
