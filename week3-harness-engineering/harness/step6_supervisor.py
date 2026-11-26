# Step 6 — Supervision: plan, fan out, fan in
# One message, three independent questions. A supervisor:
#   1. PLAN          one LLM call turns the request into a plan (JSON)
#   2. FAN OUT       one investigator per plan step, in parallel, each in its OWN context
#   3. FAN IN        collect what came back. A failed investigator is noted, not fatal
#   4. SYNTHESIZE    one reply from whatever made it
#
# Unlike a handoff (step 5), the supervisor never gives up control.
import json
from concurrent.futures import ThreadPoolExecutor

from agent import run_agent
from llm import chat
from tools import get_charges, reset_world, search_knowledge_base

CHAOS_FAIL = "technical"    # demo: this one crashes. Set "" for a clean run.

PLANNER = """Split a customer escalation into independent sub-tasks: one per area the
message really raises (billing, technical or sales). Reply with JSON only:
{"steps": [{"agent": "billing", "objective": "what to find out"}]}"""

INVESTIGATORS = {
    "billing": ("You are a billing investigator. Use get_charges to find duplicate charges. "
                "Report the charge ids, the amount, and the refund you'd recommend. Be brief.",
                [get_charges]),
    "technical": ("You are a technical investigator. Use search_knowledge_base to find known "
                  "bugs and workarounds. Report the issue, the ticket, the workaround. Be brief.",
                  [search_knowledge_base]),
    "sales": ("You are a sales investigator. Use search_knowledge_base for pricing. "
              "State the numbers that matter and the next step. Be brief.",
              [search_knowledge_base]),
}

WRITER = """You are a support lead. Using your investigators' findings, write ONE clear,
friendly reply to the customer that answers every point they raised. If an area has
no findings, say so briefly and promise a follow-up. No more than 120 words."""


def run(task):
    plan = make_plan(task)                                        # 1. plan

    with ThreadPoolExecutor() as pool:                            # 2. fan out, in parallel
        running = [pool.submit(investigate, step["agent"], step["objective"])
                   for step in plan]

    findings, failed = [], []
    for step, future in zip(plan, running):                       # 3. fan in
        try:
            findings.append(f"[{step['agent']}] {future.result()}")
        except Exception:
            failed.append(step["agent"])                          # degrade, don't die

    reply = synthesize(task, findings, failed)                    # 4. one reply
    return f"{reply}\n\n({len(findings)} of {len(plan)} investigators reported)"


def make_plan(task):
    reply = chat([
        {"role": "system", "content": PLANNER},
        {"role": "user", "content": task},
    ], json_mode=True)
    return json.loads(reply.text)["steps"]


def investigate(agent, objective):
    """One investigator: a fresh conversation, read-only tools, a short report."""
    if agent == CHAOS_FAIL:
        raise RuntimeError(f"the {agent} investigator crashed")
    system, tools = INVESTIGATORS[agent]
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": objective},
    ]
    return run_agent(messages, tools)


def synthesize(task, findings, failed):
    notes = "\n\n".join(findings) or "(none)"
    if failed:
        notes += f"\n\nNo findings from: {', '.join(failed)} (that investigation failed)."
    reply = chat([
        {"role": "system", "content": WRITER},
        {"role": "user", "content": f"The customer wrote:\n{task}\n\nFindings:\n{notes}"},
    ])
    return reply.text


TASK = ("Customer cus_88121: they were charged twice, the export button is broken "
        "in Safari, and they want pricing for 50 seats.")

if __name__ == "__main__":
    reset_world()
    print(run(TASK))
