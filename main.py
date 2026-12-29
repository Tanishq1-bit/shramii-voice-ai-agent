from app.db import init_db, save_result
from langgraph.graph import StateGraph, START, END

from app.state import VisitState
from app.agents import (
    calling_agent,
    detail_agent,
    decision_agent
)


def route_after_calling(state):
    """Route confirmed and rescheduled customers to detail collection."""

    status = state.get("status")

    if status in ("confirmed", "reschedule"):
        return "detail"

    return "decision"


def route_after_detail(state):
    """Route urgent or unclear cases to human handoff."""

    if state.get("status") == "human":
        return "human"

    return "decision"


def human_handoff_agent(state):
    """Record cases requiring human intervention."""

    return {
        "needs_human": True,
        "decision": (
            "Human follow-up required: "
            + state.get("reason", "Unclear or urgent customer case")
        )
    }


# Create graph
graph = StateGraph(VisitState)

graph.add_node("calling", calling_agent)
graph.add_node("detail", detail_agent)
graph.add_node("decision", decision_agent)
graph.add_node("human", human_handoff_agent)

# Starting point
graph.add_edge(START, "calling")

# Calling agent routing
graph.add_conditional_edges(
    "calling",
    route_after_calling,
    {
        "detail": "detail",
        "decision": "decision"
    }
)

# Detail agent routing
graph.add_conditional_edges(
    "detail",
    route_after_detail,
    {
        "human": "human",
        "decision": "decision"
    }
)

# Ending points
graph.add_edge("decision", END)
graph.add_edge("human", END)

app = graph.compile()
if __name__ == "__main__":

    result = app.invoke({
        "customer_name": "Ramesh Gupta",
        "key_pressed": "3",
        "transcript": (
            "Tomorrow morning won't work; I'll send it "
            "by the day after tomorrow between 2 and 4 PM. "
            "The AC isn't cooling properly."
        )
    })

    print("\nFINAL RESULT:")
    print(result)
if __name__ == "__main__":
    init_db()

    result = app.invoke({
        "customer_name": "Ramesh Gupta",
        "key_pressed": "3",
        "transcript": (
            "Tomorrow morning won't work; I'll send it "
            "by the day after tomorrow between 2 and 4 PM. "
            "The AC isn't cooling properly."
        )
    })

    print("\nFINAL RESULT:")
    print(result)
    save_result(result)