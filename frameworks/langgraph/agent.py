"""Research assistant as an explicit LangGraph state graph: agent -> tools -> agent ... -> respond."""

import sys

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition
from pydantic import BaseModel, Field

import research_task
from research_task import ResearchResult, Step


class ResearchAnswer(BaseModel):
    answer: str = Field(description="Short answer to the question.")
    sources: list[str] = Field(description="Note file names the answer relies on.")


class State(MessagesState):
    final: ResearchAnswer | None


@tool
def calculator(expression: str) -> str:
    """Evaluate an arithmetic expression such as '1.84 * 24 * 30'."""
    return research_task.calculator(expression)


@tool
def search_docs(query: str) -> str:
    """Search the team's notes by keyword and return matching excerpts with their file names."""
    return research_task.search_docs(query)


TOOLS = [calculator, search_docs]


def build_graph():
    config = research_task.settings()
    llm = ChatOpenAI(model=config.model, base_url=config.base_url, api_key=config.api_key, temperature=0)
    llm_with_tools = llm.bind_tools(TOOLS)
    # The structured answer comes from its own model call after the tool loop ends. It keeps tool calling
    # and output formatting apart, at the cost of one extra call per question.
    structured_llm = llm.with_structured_output(ResearchAnswer)

    def agent(state: State) -> dict:
        return {"messages": [llm_with_tools.invoke(state["messages"])]}

    def respond(state: State) -> dict:
        return {"final": structured_llm.invoke(state["messages"])}

    graph = StateGraph(State)
    graph.add_node("agent", agent)
    graph.add_node("tools", ToolNode(TOOLS))
    graph.add_node("respond", respond)
    graph.add_edge(START, "agent")
    # tools_condition routes to "tools" when the last message has tool calls, else to END; END is remapped to respond.
    graph.add_conditional_edges("agent", tools_condition, {"tools": "tools", END: "respond"})
    graph.add_edge("tools", "agent")
    graph.add_edge("respond", END)
    return graph.compile()


def run(question: str) -> ResearchResult:
    config = research_task.settings()
    state = build_graph().invoke(
        {"messages": [SystemMessage(research_task.load_instructions()), HumanMessage(question)]},
        # recursion_limit counts graph steps, not model calls. Agent and tools steps alternate,
        # so N model calls take 2N - 1 steps.
        {"recursion_limit": config.max_steps * 2 - 1},
    )
    outputs = {m.tool_call_id: m.content for m in state["messages"] if isinstance(m, ToolMessage)}
    steps = [
        Step(tool=call["name"], args=call["args"], output=str(outputs.get(call["id"], "")))
        for m in state["messages"]
        if isinstance(m, AIMessage)
        for call in m.tool_calls
    ]
    final = state["final"]
    return ResearchResult(answer=final.answer, sources=final.sources, steps=steps)


if __name__ == "__main__":
    print(run(" ".join(sys.argv[1:]) or "What is 17.5% of 2,340?"))
