# One virtualenv per Python framework, because their dependency pins clash (CrewAI needs openai 2.x,
# the others take 3.x). uv creates them quickly; https://docs.astral.sh/uv/ has install steps.
PYTHON_VERSION ?= 3.13
PY_FRAMEWORKS ?= plain_openai langgraph openai_agents pydantic_ai crewai google_adk
TS_FRAMEWORKS ?= typescript_ai_sdk typescript_mastra
FAKE_LLM_PORT ?= 8101
# Any framework venv works for the shared tests and scripts; they need only the standard library and pytest.
TOOLS_PY := frameworks/plain_openai/.venv/bin/python

.PHONY: setup setup-python setup-node test test-shared test-python test-node compare fake-llm clean

setup: setup-python setup-node

setup-python:
	@for fw in $(PY_FRAMEWORKS); do \
		echo "== $$fw"; \
		uv venv --quiet --allow-existing -p $(PYTHON_VERSION) frameworks/$$fw/.venv && \
		uv pip install --quiet -p frameworks/$$fw/.venv \
			-r frameworks/$$fw/requirements.txt -r requirements-test.txt -e . || exit 1; \
	done

setup-node:
	@for fw in $(TS_FRAMEWORKS); do \
		echo "== $$fw"; \
		(cd frameworks/$$fw && npm ci --no-audit --no-fund --loglevel=error) || exit 1; \
	done

test: test-shared test-python test-node

test-shared:
	$(TOOLS_PY) -m pytest -q -p no:cacheprovider tests

test-python:
	@for fw in $(PY_FRAMEWORKS); do \
		echo "== $$fw"; \
		(cd frameworks/$$fw && .venv/bin/python -m pytest -q -p no:warnings -p no:cacheprovider test_agent.py) || exit 1; \
	done

test-node:
	@for fw in $(TS_FRAMEWORKS); do \
		echo "== $$fw"; \
		(cd frameworks/$$fw && PYTHON=$(CURDIR)/$(TOOLS_PY) node --test agent.test.ts) || exit 1; \
	done

# Reinstalls each framework into .measure/, runs the tests and probes, then rewrites the README table.
compare:
	$(TOOLS_PY) scripts/compare.py

fake-llm:
	$(TOOLS_PY) -m research_task.fake_llm --port $(FAKE_LLM_PORT)

clean:
	rm -rf .measure .pytest_cache research_task.egg-info frameworks/*/.venv frameworks/*/node_modules
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
