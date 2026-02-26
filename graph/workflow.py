from langgraph.graph import StateGraph, END, START
from graph.state import AgentState
from graph.nodes import planner_node, validator_node, route_after_validation


def build_planning_graph():
    """构建规划工作流图"""
    workflow = StateGraph(AgentState)

    workflow.add_node("planner", planner_node)
    workflow.add_node("validator", validator_node)

    workflow.add_edge(START, "planner")
    workflow.add_edge("planner", "validator")

    workflow.add_conditional_edges(
        "validator",
        route_after_validation,
        {
            "retry": "planner",
            "end": END
        }
    )

    app = workflow.compile()
    return app
