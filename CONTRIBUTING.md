# Contributing

Issues and pull requests are welcome. The bar is fairness and evidence: a change should make a comparison more accurate, not make one framework look better.

## Setup

```bash
make setup
make test
```

Both must pass before a pull request is reviewed. You need Python 3.13, uv, Node 24 and `make`.

## Improving an existing implementation

If a framework looks worse here than it should, fix its `agent.py` or `agent.ts`:

- Use the framework's own, documented way of doing things, at the version pinned in the folder.
- Keep the task identical: the same two tools, the same instructions file, the same result shape.
- Explain in the pull request what changed and why, with a link to the framework's documentation.
- Update the framework's note in `docs/` if the friction it describes no longer applies.

## Adding a framework

1. Create `frameworks/<name>/` with `agent.py` (or `agent.ts`) exposing `run(question) -> ResearchResult`.
2. Pin runtime dependencies exactly in `requirements.txt` (or `package.json` plus `package-lock.json`).
3. Copy `test_agent.py` (or `agent.test.ts`) from an existing folder. Do not weaken the shared checks in `research_task/testing.py`; add framework-specific tests next to them if needed.
4. Add the folder to `PY_FRAMEWORKS` or `TS_FRAMEWORKS` in the [Makefile](Makefile) and to `FRAMEWORKS` in [scripts/compare.py](scripts/compare.py).
5. Write `docs/<name>.md` in the same shape as the others: mental model, code pattern, what it sent, strengths, friction, step limit. Only describe behaviour you saw or checked in the framework's own docs.
6. Remove it from the "Not yet implemented" table in the README.

If a framework cannot run offline against the fake server, do not fake it. Add it to "Not yet implemented" with the reason.

## Changing the measurements

The README table is generated. Do not edit it by hand: run `make compare` and commit the new `results/<date>/` folder with the README change. If you change how something is measured, update [docs/METHOD.md](docs/METHOD.md) in the same pull request.

## Changing the task

The golden questions, tools and corpus are shared by every implementation, so a change there touches all of them:

- Change `research_task/tools.py` and `research_task/tools.ts` together; the TypeScript suites fail if their outputs differ.
- A new golden question needs its script and expectations in `research_task/golden.py`, and every framework's tests must still pass.
- Run `make test-shared` for the tools, fake server and harness tests.

## Style

- Comments explain why, not what.
- No real API keys, `.env` files or personal data in commits. `.env.example` holds placeholders only.
- Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/), for example `fix(crewai): read steps from task messages`.
