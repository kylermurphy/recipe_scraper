# CLAUDE.md — recipe_scraper

Instructions for Claude Code **and** claude.ai/code (cloud) sessions working in this repo.
Both read this file. Edit it in dev-hub (`repos/recipe_scraper/CLAUDE.md`), not
here: this copy is replaced from the master at the start of each task.

## What this is
A Python package for scraping and parsing recipes from Instagram and general recipe
websites into a structured `Recipe` object (schema.org JSON-LD preferred, with LLM/regex
fallbacks). Feeds a separate Jekyll recipe site.

## Environment & install
- Python **>= 3.10**.
- Install (with dev extras): `pip install -e ".[dev]"`
- CLI entry point: `recipe-scraper`

## Commands
- Tests (matches CI): `pytest --cov=recipe_scraper --cov-report=xml`
- CI: `.github/workflows/tests.yml` runs pytest with coverage on Python 3.10–3.12.

## Layout (`recipe_scraper/`)
- `core.py` — `get_recipe_from_url()` entry point; routes Instagram vs website
- `fetchers/` — instagram, website fetchers
- `parsers/` — schema.org, ollama (LLM), regex parsers
- `cli.py`, `utils.py`, `tests/`

## Conventions & gotchas
- Parser preference order: schema.org → LLM (Ollama) → regex. `_source` tracks which ran.
- Instagram fetches hit 401/429 blocking — see `INSTAGRAM_BLOCKING.md`; handle these with
  clear messages and fallbacks (task **RCP-1**).
- Fix the placeholder author metadata in `pyproject.toml` (currently "Your Name").

## Learnings

Durable facts from past tasks, promoted from `log/<ID>.md` by `mark-done` (max ~15).

_None yet._

## Task protocol (dev-hub tasks)

Tasks come from **dev-hub** (`kylermurphy/dev-hub`). Its `CLAUDE.md` → **Task protocol** is the
full, authoritative version; this is the summary. Each task is self-contained: start from its
board row alone.

- **Branch** `task/<ID>-<slug>` off the default branch; never commit to `main`.
- **First commit:** sync this file from its dev-hub master
  (`repos/recipe_scraper/CLAUDE.md`). Edit instructions in the master, never here.
- **Plan** saved to dev-hub `log/<ID>.md` before heavy work, naming who does each step (main
  model or a subagent). `plan-task <ID>` discusses it and **waits for Kyle's go**;
  `run-task <ID>` plans and runs without waiting, stopping only under dev-hub `CLAUDE.md` →
  When to stop and ask. A `plan <ID>` dry run saves nothing. **Draft PR** following dev-hub's `templates/PULL_REQUEST_TEMPLATE.md`
  (not copied here): ID, what, why, how tested, DoD check.
- **Bookkeeping** (`log/<ID>.md`, `TASK_LOG.md` row, board Status → `WIP`) goes straight to
  dev-hub `main`. In a branch-restricted session it goes to the designated branch with an
  open PR instead (say so in chat; never merge it yourself). Only `mark-done <ID>` sets `Done`.
- **Stop states:** `Blocked` (fill `## Blocked / open questions`) or `Usage-stopped`; keep
  `Next step` current and resume with `pickup-task <ID>`.
- **Batches** (`multi-task`, or `plan-task` with several IDs): one branch
  `task/<ID>+<ID>+…-<slug>` and one PR for up to 5 simple tasks; each keeps its own log, and
  commits are prefixed with their ID. A `Blocked` task is dropped from the batch; the rest
  ship. Rules: dev-hub `CLAUDE.md` → Batches.
- **Features** (dev-hub `FEATURE_BOARD.md`): larger work on one long-lived branch
  `feature/<ID>-<slug>` (IDs like `<PREFIX>FA`). Its subtasks (`<PREFIX>FA1`, …) are committed
  straight onto it, each commit prefixed with the subtask ID, after merging the default branch
  in; one draft PR into `main` carries the whole feature. Rules: dev-hub `CLAUDE.md` → Features.
- **Learnings:** mark lasting findings as `Learning:` lines in the log; `mark-done` promotes
  them into `## Learnings` above (via the master).
- **Subagents:** delegate only broad/mechanical work to cheaper models, per dev-hub
  `CLAUDE.md` → Subagents; the main session does all commits and pushes.
- Run `pytest --cov=recipe_scraper` before opening the PR.
- Definition of done = the task's row on dev-hub `TASK_BOARD.md`.

## Task board
This repo's backlog IDs use the **`RCP-`** prefix.
