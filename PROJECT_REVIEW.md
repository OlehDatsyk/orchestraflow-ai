# PROJECT_REVIEW.md - OrchestraFlow AI

Self-review performed during and after the build, covering correctness,
architecture soundness, safety, and repository hygiene. Where this review
found a real bug, it was fixed in the codebase (not just documented) before
this file was written - see "Bugs found and fixed" below.

## 1. Agent separation

Verified: `agents/` contains eight independent classes
(`ProjectManagerAgent`, `PlanningAgent`, `TaskBreakdownAgent`, `RiskAgent`,
`PriorityAgent`, `QualityAgent`, `DocumentationAgent`, `ArchitectAgent`),
each with its own `SYSTEM_PROMPT` string, its own Pydantic output schema in
`core/schemas.py`, and its own `build_user_prompt()`. `orchestrator.py`
calls each one explicitly by name via `agents/registry.py` - there is no
shared "pretend to be N agents" prompt anywhere. `agent_runs` gives each
execution its own row (agent name, provider, model, timing, status), and
`tests/test_app.py::test_full_orchestration_happy_path` asserts all seven
core agents produced independent run rows in one workflow execution.

## 2. Fake-agent risk

None found. Every agent's `system_prompt()` is a distinct constant defined
in its own module; no agent's prompt is reused or aliased by another.

## 3. Prompt duplication

Each agent's prompt is unique to its responsibility. The only shared text is
the constant `PROMPT_INJECTION_NOTICE` (intentional - it is the security
boilerplate every agent must carry, not task content).

## 4. Orchestrator correctness

`run_full_workflow()` was tested with mocked agent calls covering: the happy
path (all agents succeed, quality approves first pass), the revision loop
recovering after one `needs_revision`, the revision loop exhausting
`MAX_REVISIONS`, and every agent's provider failing outright (workflow must
not crash). All four scenarios pass. Context passed to each agent is
deliberately narrow (e.g. the Documentation Agent gets only the final
milestones/tasks/risks/health snapshot, never other agents' raw prompts).

## 5. Revision loop

Confirmed bounded and functional: `needs_revision` -> re-runs Planning -> Task
Breakdown -> Risk -> Priority -> Quality with the flagged problems injected as
`revision_notes`; stops as soon as `approved` or `approved_with_changes` is
returned, or after `MAX_REVISIONS` passes with the exact required message:
*"Agent workflow stopped because maximum revision limit was reached."*

## 6. Infinite-loop protection

**Bug found and fixed during review:** the example defaults from the spec
(`MAX_AGENT_ITERATIONS=12`, `MAX_REVISIONS=2`) are mutually inconsistent -
a full pipeline with even one revision pass performs up to 1 (Project
Manager) + 3x5 (Planning/Task/Risk/Priority/Quality per pass) + 2
(Documentation/Architect) = **18** agent-stage executions, which exceeds a
limit of 12 before the revision logic ever gets a chance to run its course.
This was caught by `tests/test_app.py::test_revision_loop_and_limit`, which
failed with `stopped_max_iterations` instead of the expected
`stopped_max_revisions`. Fixed by raising the default `MAX_AGENT_ITERATIONS`
to **25** (documented inline in `core/config.py`, `.env.example`, and
`render.yaml`) - comfortably above the worst case for the default revision
limit, while still bounding runaway execution. Both the iteration cap and
the revision cap are independently configurable and independently tested.

## 7. Provider fallback

Tested directly against the router (`test_provider_fallback_chain`): a
provider raising `ProviderError(..., INVALID_KEY)` is skipped without retry
(no point retrying a bad key), and the chain falls through to the next
configured provider, which succeeds - `fallback_used=True` is correctly
reported. Retryable categories (timeout, network, malformed output, rate
limit) are retried on the *same* provider up to `MAX_AGENT_RETRIES` before
moving on. Every attempt (success or failure) is logged to `ai_logs`.

## 8. Structured output validation

`AIProvider.generate_structured()` extracts JSON (tolerating markdown code
fences) and validates it against the agent's Pydantic schema;
`test_structured_output_retry_then_fail` confirms a non-JSON response raises
`StructuredOutputError` (`malformed_output` category) and is handled by the
router without crashing, ultimately reporting `success=False` with a clear
error category rather than propagating a raw exception.

## 9. Database state

All project data is SQLAlchemy-backed (SQLite by default,
Postgres-compatible via `DATABASE_URL`), not conversational/in-memory state.
`init_db()` auto-creates the schema on startup. Verified via CRUD tests for
projects, milestones, tasks, risks, and decisions, plus an orchestration
test that reads back persisted milestones/tasks/risks/reports/agent_runs
after a full run.

## 10. Dependency engine

Deterministic, code-only (no LLM involved) - `core/dependency_engine.py`
implements DFS cycle detection, Kahn's-algorithm topological order, blocked
task detection is a real `.status` check, "ready" tasks require every
dependency task to be checked as `completed`, and critical path is a
longest-path DP over `estimated_hours`. Verified: circular dependency
creation is rejected with HTTP 400 at both `POST /tasks` (batch) and
`POST /tasks/{id}/dependencies` (incremental); a two-task chain reports the
correct blocked/ready split and correct total critical-path hours.

## 11. Frontend/backend consistency

Every path called from `static/js/api.js` corresponds to a route registered
in `app.py`; this was verified by cross-referencing the two and by an
end-to-end Playwright run that created a project through the UI, added a
milestone, a task, a risk, generated a report, and previewed it, with zero
console/page errors.

**Bug found and fixed during review:** the modal backdrop (`#modal-backdrop`,
toggled via the `hidden` attribute) was still intercepting pointer events
while "hidden," because `.modal-backdrop { display: flex; ... }` in
`style.css` had the same CSS specificity as the browser's built-in
`[hidden] { display: none }` rule and came later in the cascade, so it won.
This silently blocked every modal-opening button (New Project, New Task,
etc.) the first time the page loaded a *second* modal-capable view.
Caught by an automated Playwright click test
(`Page.click: ... intercepts pointer events`). Fixed by adding an explicit
`.modal-backdrop[hidden] { display: none !important; }` rule.

## 12. Security

- API keys are read from environment variables only (`core/config.py`),
  never written to the database, never included in any API response body
  (`/api/ai/providers` returns only `configured: bool` and the model name),
  and never logged (`ai_logs` stores provider/model/latency/error category
  only).
- Every agent's system prompt embeds the exact prompt-injection notice
  required by the spec, and every piece of user-supplied project content is
  wrapped in `<untrusted_project_data label="...">` tags before being placed
  in a prompt (see `agents/base.py::wrap_untrusted`).
- No chain-of-thought is ever requested, stored, or displayed - only the
  agents' final structured JSON and short, factual activity summaries
  (`orchestrator.py::summarize_output`).

## 13. Prompt injection

Confirmed present in every agent (`PROMPT_INJECTION_NOTICE` is included in
all eight `SYSTEM_PROMPT` constants) and structurally reinforced by wrapping
all user-supplied text in untrusted-data tags rather than interpolating it
directly into instructions.

## 14. Secrets

`.gitignore` excludes `.env`, `*.db`, `data/`, `logs/`, `generated/`, and
virtual environments; `.env.example` contains only empty placeholders.
`grep`-verified: no API key literals exist anywhere in the committed source.

## 15. Render

`render.yaml` declares a `type: web` (not `static`) service with
`buildCommand: pip install -r requirements.txt` and
`startCommand: uvicorn app:app --host 0.0.0.0 --port $PORT`, matching the
exact required command. `app.py` defines `app = FastAPI(...)` at module
scope and is importable as `app:app` - verified by running exactly that
uvicorn invocation locally.

## 16. Startup scripts

`Start App.bat` and `Start App (Mac).command` were reviewed line-by-line for
the required steps (cd to script directory, verify `app.py`/
`requirements.txt`, detect Python, create/repair `.venv`, install deps,
create `.env` from `.env.example`, launch uvicorn on port 8000, poll
`/api/health`, open the browser). The macOS script was verified executable
(`chmod +x` applied) and shell-syntax-checked with `bash -n`. The `.bat`
script cannot be executed in this Linux build environment, so it was
reviewed manually rather than run; anyone modifying it on Windows should
smoke-test it directly.

## 17. Unused dependencies

**Cleaned up during review:** `httpx` and `python-multipart` were listed in
an early draft of `requirements.txt` (per the spec's suggested package list)
but are never imported directly anywhere in the codebase - the app doesn't
parse multipart form data, and no code calls `httpx` directly (the AI SDKs
pull in their own HTTP client transitively). Removed both from
`requirements.txt` so it matches actual imports exactly; the full test
suite was re-run after the change to confirm nothing broke.

## 18. Project size & file count

Source tree (excluding `.venv/`, `data/`, `.git/`, `__pycache__/`): **42
files**, **~344 KB** - comfortably under the 100-file / 20 MB targets.

## 19. Remaining recommendations (not blocking, for future iteration)

- Add Alembic migrations before using this against a long-lived Postgres
  database in production (SQLAlchemy's `create_all` is sufficient for a
  fresh schema but won't evolve an existing one).
- Replace the workflow-status polling on the frontend with Server-Sent
  Events or WebSockets for lower-latency live agent activity.
- Add rate limiting / auth to the REST API before exposing a public deployment
  to untrusted users (currently designed as a single-tenant portfolio app).
- Consider capping `MAX_PROJECT_TASKS` enforcement to also reject Task
  Breakdown Agent output that would exceed the limit mid-revision, rather
  than silently truncating (`orchestrator._persist_tasks` currently
  truncates to the remaining budget, which is safe but silent - a decision
  log entry noting truncation would make this more visible).
