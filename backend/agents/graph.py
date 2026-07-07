"""LangGraph pipeline definition."""

from typing import TypedDict

from langgraph.graph import END, StateGraph

from agents.ingestion import run_ingestion
from agents.analysis import run_analysis
from agents.evaluation import run_evaluation
from agents.supervisor import run_done, run_supervisor


class PipelineState(TypedDict):
    """Shared state passed between all agent nodes."""

    run_id: str
    domain_keywords: list[str]
    raw_articles: list[dict]
    clean_articles: list[dict]
    trend_cards: list[dict]
    evaluated_cards: list[dict]
    errors: list[str]


def build_graph() -> StateGraph:
    """Construct and compile the linear LangGraph pipeline."""
    graph = StateGraph(PipelineState)

    graph.add_node("supervisor", run_supervisor)
    graph.add_node("ingestion", run_ingestion)
    graph.add_node("analysis", run_analysis)
    graph.add_node("evaluation", run_evaluation)
    graph.add_node("done", run_done)

    graph.set_entry_point("supervisor")
    graph.add_edge("supervisor", "ingestion")
    graph.add_edge("ingestion", "analysis")
    graph.add_edge("analysis", "evaluation")
    graph.add_edge("evaluation", "done")
    graph.add_edge("done", END)

    return graph.compile()


pipeline = build_graph()
