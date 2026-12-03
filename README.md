# AI Engineering · cohort 4

Code, slides and live visualizers for the
[AI Engineering mentorship](https://pjsofts.github.io/curriculum): build a real AI agent
from scratch, with no framework, and learn to make it reliable.

Every week is a series of small, runnable steps. The visualizer lets you pick a step,
run it and watch it work: the diagram lights up, the code view highlights the running
line, and a side panel shows what the model sees, tokens and costs.

## Weeks

| Week | Topic | Folder | Visualizer + slides |
|---|---|---|---|
| 1 | Your first agent | [`week1-agent/`](week1-agent) | http://127.0.0.1:8768 |
| 2 | Agent workflows | [`week2-agent-workflows/`](week2-agent-workflows) | http://127.0.0.1:8765 |
| 3 | Harness engineering | [`week3-harness-engineering/`](week3-harness-engineering) | http://127.0.0.1:8773 |
| 4 | Background agents | [`week4-background-agents/`](week4-background-agents) | http://127.0.0.1:8767 |

### Week 1 · Your first agent
An agent built from an empty file in ten steps: one LLM call, one tool call,
single-turn evals, the agent loop, multi-turn evals, file tools, web search,
context management, shell and code, and human approval.

### Week 2 · Agent workflows
When *not* to build an agent. Thirteen patterns side by side: prompt chaining, routing,
parallelization, ReAct, plan-and-execute, reflection, CodeAct and five multi-agent
patterns. The question behind all of them: who decides the next step, your code or the model?

### Week 3 · Harness engineering
The model decides the next step; the harness owns execution. Eight steps around one
support-desk agent, each fixing a production failure: a brittle agent, killing it
mid-run, durable execution, code mode in a sandbox, memory, handoffs, a supervisor
and human approval.

### Week 4 · Background agents
An incident agent for a pretend checkout service, built on the Inngest SDK in six steps:
a goal loop, durable steps, waiting for events, human approval, safe retries and asking
for help. You play the world: kill the agent, approve, deny or fix the gateway.

## Run any week

Each folder is self-contained, with its own README. Python 3.10+ (3.11+ for week 3).

```bash
cd week1-agent
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python server.py                                    # visualizer; slides at /slides/
```

**Replay mode** is the default: recorded model answers, so it runs offline with no API
key. Switch to **Live** after copying `.env.example` to `.env` and adding a key. Any
OpenAI-compatible endpoint works.

Slides: `←` `→` to move, `F` fullscreen, `PDF` to print. Slides marked **▶ Demo** are
where you switch to the visualizer.
