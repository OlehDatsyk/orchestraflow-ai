# OrchestraFlow AI - Beginner's Guide

This guide walks you through everything, step by step, assuming no prior
experience running a Python web app. Built by Oleh Datsyk.

## 1. What OrchestraFlow AI Is

OrchestraFlow AI is a project management web app where a team of AI agents -
not just one chatbot - plan your project for you: they break your goal into
phases and milestones, generate a task list with dependencies, identify
risks, review the plan for gaps, and write final documentation. You stay in
control: every AI suggestion can be reviewed, edited, accepted, or rejected.

## 2. The Multi-Agent Concept

Instead of one AI prompt trying to do everything at once, OrchestraFlow AI
runs **several specialised agents in sequence**, each focused on one job,
each producing a structured, validated result that gets handed to the next
agent (or to you). Think of it like a real team: a project manager, a
planner, a task breakdown specialist, a risk analyst, and so on - except
each "team member" here is a dedicated piece of code with its own AI prompt.

## 3. Agent Roles (Plain English)

- **Project Manager** - reads your project intake and figures out what's
  missing, what the objectives are, and what needs to happen next.
- **Planning** - turns the goal into phases (like Discovery, Development,
  Testing) and milestones with target dates.
- **Task Breakdown** - turns each milestone into concrete tasks with effort
  estimates, required skills, and dependencies.
- **Risk Analyst** - lists realistic risks (technical, timeline, budget,
  security, etc.) with mitigation ideas.
- **Resource & Priority** - looks at your team size and the task dependency
  graph (computed by real code, not AI) and gives practical advice on what
  to prioritise.
- **Quality Reviewer** - critiques the whole plan and either approves it or
  sends it back for another pass.
- **Documentation** - writes the final charter, status report, and executive
  summary from the finished plan.
- **Technical Architect** *(optional)* - for software projects, suggests a
  tech stack and architecture.

## 4. Requirements

- A computer running Windows 10/11 or macOS.
- About 200MB of free disk space.
- Internet access (only needed if you want AI features - the rest of the app
  works fully offline against your local database).

## 5. Installing Python

You need **Python 3.11 or newer**.

- **Windows:** Download from [python.org/downloads](https://www.python.org/downloads/).
  During installation, **check the box "Add Python to PATH"** - this is
  important, the startup script depends on it.
- **macOS:** Either download from python.org, or if you use Homebrew:
  `brew install python@3.11`.

To check what you have installed, open a terminal (Command Prompt on
Windows, Terminal on macOS) and run:
```
python --version
```
(on macOS it may be `python3 --version`)

## 6. VS Code (Optional but Recommended)

You don't need an editor to *run* the app, but if you want to look at or
modify the code, [Visual Studio Code](https://code.visualstudio.com/) is a
free, friendly editor. Just open the `orchestraflow-ai` folder in it.

## 7. The `.env` File

This is where you optionally put your AI API keys. It is created
automatically the first time you run the startup script (copied from
`.env.example`). Open it with any text editor (Notepad, TextEdit, VS Code).
**Never share this file or commit it to GitHub** - it's already excluded via
`.gitignore`.

## 8. Getting an OpenAI API Key

1. Go to [platform.openai.com](https://platform.openai.com) and sign up/log in.
2. Go to API Keys, create a new key.
3. Paste it into `.env` as `OPENAI_API_KEY=sk-...`.

## 9. Getting an Anthropic (Claude) API Key

1. Go to [console.anthropic.com](https://console.anthropic.com) and sign up/log in.
2. Create an API key.
3. Paste it into `.env` as `ANTHROPIC_API_KEY=sk-ant-...`.

## 10. Getting a Google Gemini API Key

1. Go to [aistudio.google.com](https://aistudio.google.com) (Google AI Studio).
2. Create an API key.
3. Paste it into `.env` as `GEMINI_API_KEY=AIza...`.

You only need **one** of these three to unlock the AI workflow - more gives
you automatic fallback if one provider has an outage or runs out of quota.

## 11. Dependencies

You don't need to install anything manually - the startup scripts do this
for you automatically inside an isolated virtual environment (a private,
self-contained copy of Python packages just for this app, stored in a
`.venv` folder). This keeps your system Python untouched.

## 12. Manual Startup (Any OS)

If you prefer not to use the startup scripts:
```bash
python3 -m venv .venv
source .venv/bin/activate # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env # Windows: copy .env.example .env
uvicorn app:app --host 127.0.0.1 --port 8000 --reload
```
Then open `http://localhost:8000` in your browser.

## 13. Windows: `Start App.bat`

Double-click `Start App.bat`. It will:
1. Check that Python 3.11+ is installed.
2. Create (or repair) the virtual environment.
3. Install all dependencies.
4. Create `.env` if it doesn't exist yet.
5. Start the server in its own window.
6. Wait for it to become healthy, then open it in Chrome (or your default browser).

Leave the "OrchestraFlow AI Server" window open while you use the app; close
it to stop the server.

## 14. macOS: `Start App (Mac).command`

First time only, make it executable:
```bash
chmod +x "Start App (Mac).command"
```
Then just double-click it in Finder (or run it from Terminal). It performs
the same steps as the Windows script and opens your default browser at
`http://localhost:8000`. Press `Ctrl+C` in its terminal window to stop it.

## 15. Creating a Project

Go to **Projects -> + New Project** (or use a template via **Use Template**).
Fill in whatever you know - name, goal, deadline, budget, team size,
constraints, technology, deliverables. Nothing is required except a name;
anything else missing will simply be flagged later by the Project Manager
Agent as something to clarify.

## 16. Running Agents

From a project's **Agents** page, you can run any single agent on demand
("Run" button on its card) or run the whole pipeline at once ("Run Full
Agent Workflow", also available on the Overview page). Each agent card shows
its last run's provider, duration, and a "View Output" button.

## 17. Running the Full Workflow

Clicking "Run Full Agent Workflow" kicks off the entire pipeline described
in the README (Project Manager -> Planning -> Task Breakdown -> Risk -> Priority
-> Quality Review -> [revision loop if needed] -> Documentation -> Architect).
The page polls for progress automatically and shows a toast when it finishes.

## 18. Reviewing Agent Outputs

Every agent run appears in **Agent Runs** with its provider, model, duration,
and whether a fallback provider was used. Click "View" to see its full
structured output (never hidden reasoning - only the final, validated
result).

## 19. Accepting / Rejecting Suggestions

AI-generated milestones, tasks, and risks appear with a **✨ AI Suggested**
badge and stay separate from your own data until you click **Accept** (or
just edit/delete them like anything else). This is intentional - the AI
assists, it never silently overwrites your project.

## 20. Milestones

Manage milestones on the **Milestones** page: create, edit, mark status,
delete. AI-suggested milestones show the AI badge until accepted.

## 21. Tasks

The **Tasks** page is a Kanban board (To Do / In Progress / Blocked / Review
/ Completed). Click any task to edit it, change its status/priority, assign
a milestone, or manage its dependencies.

## 22. Risks

The **Risks** page is your Risk Register: category, probability, impact,
severity, mitigation, and contingency for each risk.

## 23. Dependencies

The **Dependencies** page shows a computed graph (not AI-generated!) of
which tasks are ready to start, which are blocked, the critical path, and
any bottleneck tasks. Circular dependencies are detected and rejected the
moment you try to create one.

## 24. Reports

The **Documents** page lets you generate exportable reports (Project Plan,
Task List, Risk Register, Status Report, Executive Summary, Project Charter,
Quality Review, Full AI Documentation) in Markdown, HTML, TXT, or JSON -
these work even without any AI configured, using your live project data.

## 25. Provider Routing

On **Settings** (or per-agent on the **Agents** page), choose which AI
provider each agent should use, or leave it on `auto` to use the default
fallback chain from your `.env` file.

## 26. Fallback

If an agent's assigned provider fails (bad key, rate limit, timeout,
outage), OrchestraFlow AI automatically retries and then falls through to
the next configured provider - you'll see "fallback used" on that agent run.

## 27. Troubleshooting

- **"No AI provider configured"** - add at least one API key to `.env` and
  restart the app.
- **Startup script fails at Python check** - reinstall Python and make sure
  "Add to PATH" was checked (Windows).
- **Browser doesn't open automatically** - open `http://localhost:8000`
  manually.
- **Port 8000 already in use** - stop whatever else is using it, or edit the
  `uvicorn` command in the startup script to use a different port (and
  update the URL you open accordingly).
- **Dependency install fails** - check your internet connection; some
  corporate networks block package registries.

## 28. GitHub

```bash
git init
git add .
git commit -m "Initial commit"
git branch -M main
git remote add origin https://github.com/<you>/orchestraflow-ai.git
git push -u origin main
```

## 29. Render

Create a **Web Service** (not a Static Site) from your GitHub repo:
- Build Command: `pip install -r requirements.txt`
- Start Command: `uvicorn app:app --host 0.0.0.0 --port $PORT`

Add your API keys as environment variables in the Render dashboard - never
commit them to the repo.

## 30. Environment Variables

See `.env.example` for the full list with comments. All are optional except
for the app simply needing to exist as a file - the app has sensible
defaults for everything.

## 31. Stopping the App

- **Windows:** close the "OrchestraFlow AI Server" window.
- **macOS:** press `Ctrl+C` in the terminal window running the script.

---

Built by **Oleh Datsyk**.
