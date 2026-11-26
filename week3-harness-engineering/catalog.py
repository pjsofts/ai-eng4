"""Every step the page can show: title, example input, diagram and data views.

A diagram node lights up when the function in `fn` runs. Extra rules pick
between nodes for the same function:
    "in":     the function that called it directly      {"fn": "chat", "in": "make_plan"}
    "within": a function anywhere above it              {"fn": "chat", "within": "summarize"}
    "prompt": text in the system prompt of a chat()     {"fn": "chat", "prompt": "triage"}
    "arg":    one of its own arguments                  {"fn": "investigate", "arg": ["agent", "sales"]}
    "under":  an argument of a function above it        {"fn": "run_code", "under": ["run_tool", "agent", "billing"]}

Positions are grid units (x to the right, y down). Edges are
(from, to, decided_by, label); decided_by is "code" or "model".

`views` maps a function name to how its result is drawn in the Data panel.
"""
import ast
from pathlib import Path

HARNESS = Path(__file__).parent / "harness"

MODULES = [
    ("The harness core", ["step0_brittle_agent", "step1_kill_it", "step2_durable", "step3_code_mode"]),
    ("The control plane", ["step4_memory", "step5_handoff", "step6_supervisor", "step7_approval"]),
]

DANGEROUS = {"send_reply", "issue_refund"}


def node(id, label, kind, x, y, fn=None, **match):
    return {"id": id, "label": label, "kind": kind, "x": x, "y": y, "match": {"fn": fn or id, **match}}


def code(id, label, x, y, **kw):
    return node(id, label, "code", x, y, **kw)


def agent(id, label, x, y, **kw):
    return node(id, label, "agent", x, y, **kw)


def llm(id, label, x, y, **kw):
    return node(id, label, "llm", x, y, fn="chat", **kw)


def tool(fn, x, y, id=None, **kw):
    kind = "danger" if fn in DANGEROUS else "tool"
    return node(id or fn, f"{fn}()", kind, x, y, fn=fn, **kw)


def io(x_in, y_in, x_out, y_out):
    return [{"id": "input", "label": "Input", "kind": "io", "x": x_in, "y": y_in},
            {"id": "output", "label": "Output", "kind": "io", "x": x_out, "y": y_out}]


def tool_row(llm_id, names, y, x0, gap=1.25, suffix="", **match):
    """A row of tools under an LLM node: the model asks, the code runs and answers."""
    nodes, edges = [], []
    for i, name in enumerate(names):
        id = name + suffix
        nodes.append(tool(name, x0 + i * gap, y, id=id, **match))
        edges += [(llm_id, id, "model", "act" if i == 0 else ""), (id, llm_id, "code", "observe" if i == 0 else "")]
    return nodes, edges


def step_row(names, y, x0, gap=1.25):
    """A row of tools run by wf.step(): the journal decides if they run at all."""
    nodes = [tool(name, x0 + i * gap, y) for i, name in enumerate(names)]
    edges = [("step", name, "code", "run it" if i == 0 else "") for i, name in enumerate(names)]
    edges += [(name, "step", "code", "") for name in names]
    return nodes, edges


def example(step):
    """The TASK at the bottom of each step file is its example input."""
    tree = ast.parse((HARNESS / f"{step}.py").read_text())
    for statement in tree.body:
        if isinstance(statement, ast.Assign) and getattr(statement.targets[0], "id", "") == "TASK":
            return ast.literal_eval(statement.value)
    return ""


TRIAGE_TOOLS = ["classify_item", "search_knowledge_base", "draft_reply", "send_reply"]
BRITTLE_TOOLS, BRITTLE_EDGES = tool_row("chat", TRIAGE_TOOLS, 2.4, 0.95)
DURABLE_TOOLS, DURABLE_EDGES = step_row(TRIAGE_TOOLS, 2.6, 2.1)
CODE_TOOLS, CODE_EDGES = tool_row("chat", ["classify_item", "run_code", "draft_reply", "send_reply"], 2.35, 0.95)
MEMORY_TOOLS, MEMORY_EDGES = tool_row("chat", TRIAGE_TOOLS, 2.6, 1.7)
TRIAGE_ROW, TRIAGE_EDGES = tool_row("llm_triage", ["classify_item", "run_code", "draft_reply", "send_reply"],
                                    -1.2, 1.4, suffix="_t", under=["run_tool", "agent", "triage"])
BILLING_ROW, BILLING_EDGES = tool_row("llm_billing", ["run_code", "issue_refund", "draft_reply", "send_reply"],
                                      3.8, 1.4, suffix="_b", under=["run_tool", "agent", "billing"])
REFUND_TOOLS, REFUND_EDGES = step_row(["run_code", "issue_refund", "draft_reply", "send_reply"], 2.6, 2.1)

JOURNAL_NODES = [
    code("open", "Open the journal", 1.3, 0, fn="Workflow.__init__"),
    code("step", "wf.step(): run once", 2.75, 1.3, fn="Workflow.step"),
    code("cached", "↺ From the journal", 2.75, 0, fn="Workflow.cached"),
    code("save", "✔ Save to journal", 4.25, 0, fn="Workflow.save"),
    llm("chat", "LLM: think", 4.25, 1.3),
]
JOURNAL_EDGES = [
    ("step", "cached", "code", "done before"),
    ("step", "chat", "code", "new"),
    ("step", "save", "code", ""),
    ("chat", "step", "code", ""),
]

STEPS = {
    "step0_brittle_agent": {
        "title": "0 · The brittle agent",
        "decides": "model, unchecked",
        "summary": "A while loop with an LLM in the middle. The tools run the moment the model asks: "
                   "send_reply emails three customers, and nobody approved anything.",
        "hint": "It works. Now look at it: state in a list, tools unchecked, the list only grows.",
        "nodes": io(0, 1, 4.1, -0.3) + [
            agent("brittle_agent", "Agent loop", 1.3, 1),
            llm("chat", "LLM: think", 2.7, 1),
        ] + BRITTLE_TOOLS,
        "edges": [
            ("input", "brittle_agent", "code", ""),
            ("brittle_agent", "chat", "code", "messages"),
            ("brittle_agent", "output", "code", "answer"),
        ] + BRITTLE_EDGES,
        "views": {"send_reply": "outbox"},
    },
    "step1_kill_it": {
        "title": "1 · Kill it mid-run",
        "decides": "nothing survives",
        "summary": "The same agent. After the 2nd email the process dies. We restart it: the messages "
                   "list is gone, so it starts over, pays for every LLM call again, and re-sends.",
        "hint": "Watch the Outbox card: item-1 and item-2 get two emails each.",
        "nodes": io(0, 1, 4.1, -0.3) + [
            agent("brittle_agent", "Agent loop", 1.3, 1),
            llm("chat", "LLM: think", 2.7, 1),
            code("pull_the_plug", "💥 Ctrl-C (demo)", 2.7, -0.3),
        ] + BRITTLE_TOOLS,
        "edges": [
            ("input", "brittle_agent", "code", ""),
            ("brittle_agent", "chat", "code", "messages"),
            ("brittle_agent", "pull_the_plug", "code", "after each tool"),
            ("brittle_agent", "brittle_agent", "code", "restart: from zero"),
            ("brittle_agent", "output", "code", "answer"),
        ] + BRITTLE_EDGES,
        "views": {"send_reply": "outbox", "pull_the_plug": "crash"},
    },
    "step2_durable": {
        "title": "2 · Durable execution",
        "decides": "the journal",
        "summary": "Every model call and tool call is a step, saved to a journal when it ends. Same crash, "
                   "same restart, same workflow id: finished steps come back from the journal.",
        "hint": "After the restart, the Journal card fills with ↺: no LLM calls, no emails. Then work goes on.",
        "nodes": io(0, 1.3, 1.3, 2.75) + [
            agent("support_workflow", "Durable workflow", 1.3, 1.3),
            code("pull_the_plug", "💥 Ctrl-C (demo)", 0, 2.75),
        ] + JOURNAL_NODES + DURABLE_TOOLS,
        "edges": [
            ("input", "support_workflow", "code", ""),
            ("support_workflow", "open", "code", "first"),
            ("support_workflow", "step", "code", "every call"),
            ("support_workflow", "pull_the_plug", "code", ""),
            ("support_workflow", "support_workflow", "code", "restart: same id"),
            ("support_workflow", "output", "code", "answer"),
        ] + JOURNAL_EDGES + DURABLE_EDGES,
        "views": {"send_reply": "outbox", "pull_the_plug": "crash", "Workflow.__init__": "journal_open",
                  "Workflow.save": "journal", "Workflow.cached": "journal"},
    },
    "step3_code_mode": {
        "title": "3 · Code mode, in a sandbox",
        "decides": "a separate process",
        "summary": "The agent writes ONE program instead of a chain of tool calls. The program runs in a "
                   "sandbox: another process, a timeout, no imports. A bug comes back as a tool result.",
        "hint": "The first program has a bug (KeyError). The error goes back, and the model fixes it.",
        "nodes": io(0, 1, 4.1, -0.3) + [
            agent("run_agent", "Agent loop", 1.3, 1),
            llm("chat", "LLM: think", 2.7, 1),
            node("run_in_sandbox", "Sandbox: new process", "sandbox", 2.2, 3.7),
        ] + CODE_TOOLS,
        "edges": [
            ("input", "run_agent", "code", ""),
            ("run_agent", "chat", "code", "messages"),
            ("run_agent", "output", "code", "answer"),
            ("run_code", "run_in_sandbox", "code", "the program"),
            ("run_in_sandbox", "run_code", "code", "JSON or an error"),
        ] + CODE_EDGES,
        "views": {"run_code": "sandbox", "send_reply": "outbox"},
    },
    "step4_memory": {
        "title": "4 · Memory and context",
        "decides": "a token budget",
        "summary": "Five items, sixteen turns. Each call gets a context built fresh: rules, task, a running "
                   "summary, recent turns. Over the budget, the oldest turns become the summary.",
        "hint": "Watch the token chart: the context saws up and down; “send everything” only climbs. Try Fast.",
        "tokens": True,
        "nodes": io(0, 1.3, 1.3, 0) + [
            agent("memory_agent", "Agent loop", 1.3, 1.3),
            code("compact", "Compact old turns", 2.8, 0),
            llm("llm_summarize", "LLM: summarize", 4.3, 0, within="summarize"),
            code("build_context", "Build the context", 2.8, 1.3),
            llm("chat", "LLM: think", 4.3, 1.3),
        ] + MEMORY_TOOLS,
        "edges": [
            ("input", "memory_agent", "code", ""),
            ("memory_agent", "compact", "code", "over budget"),
            ("compact", "llm_summarize", "code", "old turns"),
            ("memory_agent", "build_context", "code", "every turn"),
            ("build_context", "chat", "code", "context"),
            ("memory_agent", "output", "code", "answer"),
        ] + MEMORY_EDGES,
        "views": {"summarize": "summary", "send_reply": "outbox"},
    },
    "step5_handoff": {
        "title": "5 · Routing and handoffs",
        "decides": "who is driving",
        "summary": "Triage can't issue refunds: it doesn't have the tool. It hands off to billing. "
                   "The harness catches handoff(), swaps the system prompt and tools, keeps the conversation.",
        "hint": "Compare the two tool rows: issue_refund exists only under billing.",
        "nodes": io(0, 1.3, 5.6, 1.3) + [
            agent("run_agents", "Agent runtime", 1.3, 1.3),
            llm("llm_triage", "LLM as triage", 2.85, 0.15, prompt="triage agent"),
            code("take_handoff", "Switch the driver", 4.3, 1.3),
            llm("llm_billing", "LLM as billing", 2.85, 2.45, prompt="billing and refunds"),
        ] + TRIAGE_ROW + BILLING_ROW,
        "edges": [
            ("input", "run_agents", "code", ""),
            ("run_agents", "llm_triage", "code", "triage drives"),
            ("llm_triage", "take_handoff", "model", "handoff()"),
            ("take_handoff", "llm_billing", "code", "same conversation"),
            ("run_agents", "output", "code", "answer"),
        ] + TRIAGE_EDGES + BILLING_EDGES,
        "views": {"take_handoff": "handoff", "send_reply": "outbox", "issue_refund": "outbox"},
    },
    "step6_supervisor": {
        "title": "6 · Supervision",
        "decides": "the supervisor, always",
        "summary": "Plan, fan out three investigators in parallel (each in its own context), fan in, "
                   "synthesize. The technical investigator crashes: the supervisor keeps going.",
        "hint": "CHAOS_FAIL = \"technical\" at the top of the file. Set it to \"\" for a clean run.",
        "nodes": io(0, 1.3, 7.1, 1.3) + [
            llm("llm_plan", "LLM: plan", 1.4, 1.3, within="make_plan"),
            agent("inv_billing", "Billing investigator", 2.9, 0.05, fn="investigate", arg=["agent", "billing"]),
            agent("inv_technical", "Technical investigator", 2.9, 1.3, fn="investigate", arg=["agent", "technical"]),
            agent("inv_sales", "Sales investigator", 2.9, 2.55, fn="investigate", arg=["agent", "sales"]),
            llm("llm_billing", "LLM · own context", 4.35, 0.05, under=["investigate", "agent", "billing"]),
            llm("llm_technical", "LLM · own context", 4.35, 1.3, under=["investigate", "agent", "technical"]),
            llm("llm_sales", "LLM · own context", 4.35, 2.55, under=["investigate", "agent", "sales"]),
            llm("llm_synth", "LLM: synthesize", 5.8, 1.3, within="synthesize"),
        ],
        "edges": [
            ("input", "llm_plan", "code", ""),
            ("llm_plan", "inv_billing", "code", "fan out"),
            ("llm_plan", "inv_technical", "code", ""),
            ("llm_plan", "inv_sales", "code", ""),
            ("inv_billing", "llm_billing", "code", ""),
            ("inv_technical", "llm_technical", "code", ""),
            ("inv_sales", "llm_sales", "code", ""),
            ("inv_billing", "llm_synth", "code", "fan in"),
            ("inv_technical", "llm_synth", "code", ""),
            ("inv_sales", "llm_synth", "code", ""),
            ("llm_synth", "output", "code", ""),
        ],
        "views": {"make_plan": "plan", "investigate": "subagent"},
        "enter_views": {"investigate": "subagent"},
    },
    "step7_approval": {
        "title": "7 · Human in the loop",
        "decides": "a person, durably",
        "summary": "issue_refund needs a person's yes. The workflow suspends: it returns, nothing stays in "
                   "memory. The answer goes into the journal, and the workflow resumes from it.",
        "hint": "Answer N first: no money moves. Then run again and answer Y.",
        "ask": "The workflow is suspended · nothing is running · a person decides",
        "nodes": io(0, 1.3, 0, 2.7) + [
            agent("refund_workflow", "Durable workflow", 1.3, 1.3),
            code("recv", "wf.recv(): an answer yet?", 1.3, 2.7, fn="Workflow.recv"),
            node("person", "A person decides", "human", 2.75, 3.9, fn="person_approves"),
            code("send", "send(): into the journal", 1.3, 3.9, fn="send"),
        ] + JOURNAL_NODES + REFUND_TOOLS,
        "edges": [
            ("input", "refund_workflow", "code", ""),
            ("refund_workflow", "open", "code", "first"),
            ("refund_workflow", "step", "code", "every call"),
            ("refund_workflow", "recv", "code", "issue_refund?"),
            ("refund_workflow", "person", "code", "⏸ WAITING"),
            ("person", "send", "code", "yes / no"),
            ("send", "save", "code", ""),
            ("send", "refund_workflow", "code", "resume: same id"),
            ("refund_workflow", "output", "code", "answer"),
        ] + JOURNAL_EDGES + REFUND_EDGES,
        "views": {"send_reply": "outbox", "issue_refund": "outbox", "Workflow.__init__": "journal_open",
                  "Workflow.save": "journal", "Workflow.cached": "journal", "Workflow.recv": "recv"},
    },
}

for _name, _step in STEPS.items():
    _step["example"] = example(_name)
