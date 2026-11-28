"""Run one framework on every golden question and save the raw requests it sent to the fake server.

It also runs one question with a step limit that is too low, to record how the run ends.

Usage, from inside a framework folder with its virtualenv:  python ../../scripts/probe.py OUT.json
scripts/compare.py runs this for each Python framework and classifies the requests.
"""

import importlib
import json
import os
import sys

from research_task.testing import GOLDEN, fake_llm_env

# Run as a script, Python puts scripts/ on the path; the agent module lives in the current directory.
sys.path.insert(0, os.getcwd())

with fake_llm_env() as server:
    agent = importlib.import_module("agent")
    requests = {}
    for case in GOLDEN:
        server.requests.clear()
        agent.run(case.question)
        requests[case.id] = list(server.requests)

    # Step limit: the GPU question needs three model calls; allow two and record what the implementation does.
    case = next(c for c in GOLDEN if c.id == "lookup_then_calculate")
    os.environ["AGENT_MAX_STEPS"] = "2"
    server.requests.clear()
    try:
        result = agent.run(case.question)
        outcome = "returned an answer" if result.answer else "returned an empty answer"
    except Exception as exc:  # noqa: BLE001 - recording whatever the framework raises is the point
        outcome = f"raised {type(exc).__name__}"
    step_limit = {"outcome": outcome, "model_calls": len(server.requests)}

with open(sys.argv[1], "w", encoding="utf-8") as out:
    json.dump({"requests": requests, "blocked": server.blocked, "step_limit": step_limit}, out)
