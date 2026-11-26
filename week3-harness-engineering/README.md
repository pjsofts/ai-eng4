# Week 3 · Harness Engineering: live visualizer + slides

*Stop building scripts. Build the harness.* Eight small steps of plain Python,
no framework: the runtime around an LLM loop that makes it survive production.
It is durable, sandboxed, memory-aware, coordinated and human-gated. The agent is a boring
support-desk dummy that stays the same all week. **The harness is the protagonist.**

> The model decides the next step. The harness owns execution.

Pick a step, press **Enter**, and watch it run: the diagram lights up each
function, the code view highlights the line that is running, and the **Data**
panel shows what the harness sees: the conversation, the outbox (emails and
refunds, which can't be undone), the durable journal, the sandboxed program,
the token chart, the supervisor's plan, and handoffs.

Every step also runs on its own:

```bash
cd harness && python step2_durable.py
```

## Run it

Requires Python 3.11+.

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt                      # openai, python-dotenv
cp .env.example .env          # only needed for Live mode
python server.py              # → http://127.0.0.1:8773
```

The slides are served by the same server at **http://127.0.0.1:8773/slides/**
(or open `slides/index.html` directly). `←` `→` to move, `F` fullscreen, `PDF` to print.
Slides marked **▶ Demo · Step N** are where you switch to the visualizer.

## Replay vs Live

- **Replay** (default) needs no key and no network. The model's replies are
  scripted for the example inputs, but **everything else runs for real**: the
  sandbox runs the programs in another process, the journal is written to
  `harness/runs/`, emails and refunds land in the outbox. Other inputs ask you
  to switch to Live.
- **Live** calls `MODEL` from `.env` (any OpenAI-compatible endpoint). The
  harness behaves the same; the model's path through the task will differ.

## The steps

| | File | The pain | The harness adds | Watch for |
|---|---|---|---|---|
| 0 | `step0_brittle_agent.py` | a while loop with an LLM in it | nothing yet | 3 emails, nobody approved |
| 1 | `step1_kill_it.py` | the process dies after a side effect | nothing: restart from zero | 5 emails, 2 DUPLICATES, 9 LLM calls |
| 2 | `step2_durable.py` | same crash | a journal: every call is a step | 15 steps ↺ from the journal, 3 emails |
| 3 | `step3_code_mode.py` | the model runs code | a sandbox: another process, a timeout | KeyError → the model fixes its code |
| 4 | `step4_memory.py` | the context grows forever | a context built under a token budget | the token chart saws; “everything” climbs |
| 5 | `step5_handoff.py` | one agent holds every power | agents as data, handoff, least privilege | issue_refund only under billing |
| 6 | `step6_supervisor.py` | sub-agents fail | plan, parallel fan-out, fan-in, degrade | technical crashes; 2 of 3 report |
| 7 | `step7_approval.py` | approval blocks the server | durable suspend / resume | answer **N**, then **Y** |

Shared code:

```
harness/
  llm.py             chat(): the only code that talks to the model
  tools.py           the support desk: safe and dangerous tools, the outbox, the demo crash
  agent.py           run_agent(): the week 1 loop (step 3 and the investigators use it)
  durable.py         Workflow: step(), the journal, recv() and send()   (steps 2, 7)
  sandbox.py         run_in_sandbox(): model code in another process   (step 3)
  sandbox_runner.py  what runs inside that process
  memory.py          estimate_tokens, build_context, compact            (step 4)
  agents.py          Agent: name, system prompt, tools                  (steps 5, 7)
catalog.py   titles, example inputs and the diagram of each step
replay.py    scripted model replies for Replay mode
server.py    runs a step under sys.settrace and streams events (SSE)
ui/          the visualizer page
slides/      the slides
```

You can edit the files in `harness/` while the server is running. Each run
reloads them. Try `CHAOS_FAIL = ""` in step 6, or a smaller
`MAX_CONTEXT_TOKENS` in `memory.py`.

`python harness/sandbox.py` runs the sandbox guardrails on their own: an endless
loop, `import os`, `open()`, and a bug.

## On stage

Same keys as the other weeks: `Enter` run, `S` step mode, `Space` next,
`↑` `↓` change step, `-` `=` speed, `1` `2` `3` layout, `[` `]` code file,
`D` Data / Trace panel, `L` hide it, `T` theme, `?` help.
In step 7, the `input()` call becomes a dialog showing the refund: **`Y`** yes, **`N`** no.

Good live moments:
- Step 1 then step 2: same crash. The Outbox card goes red with duplicates, then stays clean.
- Step 2: the “↻ opened again · 15 finished steps on disk” line in the Journal card.
- Step 3: the red sandbox card (KeyError), then the green one ($49.00).
- Step 4 on Fast: the two lines of the token chart pulling apart.
- Step 5: the Handoff card, and the two tool rows in the diagram.
- Step 6: the red technical investigator; the reply still covers billing and pricing.
- Step 7: answer N (no money moves), run again, answer Y ($49.00, once).

The material follows the `complete` branch of `harness-engineering`
(TypeScript + DBOS), rewritten as plain Python with no dependencies beyond
`openai`: the journal stands in for DBOS, a subprocess for e2b.
