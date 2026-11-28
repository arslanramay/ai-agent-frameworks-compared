# LangGraph

Tested with `langgraph` 1.2.24 and `langchain-openai` 1.8.5 on Python 3.13. Code: [frameworks/langgraph/agent.py](../frameworks/langgraph/agent.py).

## Mental model

LangGraph describes itself as a low-level orchestration framework for stateful agents. You define a state type, write each step as a node (a function that takes the state and returns an update), and connect nodes with edges, some of them conditional. The compiled graph runs exactly the flow you drew. An agent loop is just one graph shape: model node, tool node, and an edge that goes back to the model while it keeps asking for tools.

## The code pattern

```python
graph = StateGraph(State)
graph.add_node("agent", agent)
graph.add_node("tools", ToolNode(TOOLS))
graph.add_node("respond", respond)
graph.add_edge(START, "agent")
graph.add_conditional_edges("agent", tools_condition, {"tools": "tools", END: "respond"})
graph.add_edge("tools", "agent")
graph.add_edge("respond", END)
```

The model comes from `langchain-openai`'s `ChatOpenAI`, pointed at the base URL. Tools are LangChain `@tool` functions; their schema comes from the type hints and docstring.

## What it sent

During the loop, the model sees the tools and no output schema. When it stops asking for tools, the `respond` node makes one more call with `with_structured_output(ResearchAnswer)`, which sent a JSON schema `response_format` and no tools. That is one extra call per question compared with the other frameworks: a cost of this design, not of LangGraph as such.

## Strengths seen here

- The control flow is in your code. Adding a review step, a branch or a retry is another node and edge, not a framework setting.
- The run's state, including every message and tool call, comes back as plain data, so building `steps` was a simple scan of `AIMessage.tool_calls` and `ToolMessage` results.
- A moderate install for what it offers, and no network calls during the tests even though `langsmith` is installed as a dependency.
- Its README lists durable execution, human-in-the-loop and memory. This repository does not exercise them, but the graph above is where they would attach.

## Friction

- **The prebuilt agent is deprecated.** `langgraph.prebuilt.create_react_agent` still exists in 1.2.24 but is marked deprecated in favour of `create_agent` in the separate `langchain` package. Building the graph by hand avoided an extra dependency and kept to LangGraph's own pieces, at the cost of a few more lines.
- **Two packages, two version streams.** The model wrapper lives in `langchain-openai`, built on `langchain-core`. Keep their versions in step with LangGraph's.
- **The step limit counts graph steps, not model calls.** `recursion_limit` caps graph steps, so a limit of "eight model calls" has to be translated: agent and tools steps alternate, so N model calls take 2N - 1 steps. A first attempt at that arithmetic allowed one call too many, which the step-limit probe caught. Hitting the limit raises `GraphRecursionError`.

## Step limit

`recursion_limit` passed in the run config. With `AGENT_MAX_STEPS=2` it becomes a recursion limit of 3, and the run raises `GraphRecursionError`; the model calls made are in the [results](../README.md#results).

## Links

- [langchain-ai/langgraph](https://github.com/langchain-ai/langgraph)
- [LangGraph documentation](https://docs.langchain.com/oss/python/langgraph/overview)
