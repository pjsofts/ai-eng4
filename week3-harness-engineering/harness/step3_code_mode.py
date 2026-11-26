# Step 3 — Code mode, in a sandbox
# A billing dispute takes a chain of tool calls: fetch the charges, read them,
# compare them, compute the refund. Every hop goes through the model, and the
# math is done "in its head", which is where LLMs are weakest.
#
# Code mode: the agent writes ONE short program that does it all.
# Now we run code a model wrote, so it runs in the sandbox (sandbox.py):
# another process, a timeout, no imports, no files. A crash in the program
# is just a tool result: the model reads the error and fixes its code.
from agent import run_agent
from tools import classify_item, draft_reply, reset_world, run_code, send_reply, world

SYSTEM = """You are a support triage agent.
For each work item:
1. Classify it with classify_item.
2. If it needs data or math (a billing dispute, a known bug), write ONE program with run_code.
3. Draft a reply with draft_reply, using what the program found.
4. Send the reply with send_reply.
Work through every item, then briefly summarize what you did."""


def run(task):
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": task},
    ]
    answer = run_agent(messages, [classify_item, run_code, draft_reply, send_reply])
    return f"{answer}\n\n{world()}"


TASK = """Handle these work items:
- item-1 (billing): Customer cus_88121 says they were charged twice. Find the duplicate charge and tell them the exact refund amount, in dollars.
- item-2 (bug_report): "The export button fails on Safari.\""""

if __name__ == "__main__":
    reset_world()
    print(run(TASK))
