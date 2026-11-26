# Step 2 — Durable execution
# The same crash. But now every model call and every tool call is a STEP of
# a durable workflow (durable.py), written to a journal the moment it ends.
#
# The restarted process runs the SAME workflow id. Finished steps come back
# from the journal: no LLM call, no email. Work resumes at the first step
# that never finished.
from durable import Workflow
from llm import chat, tool_calls, tool_result
from tools import (Crash, classify_item, crash_after_emails, draft_reply, pull_the_plug,
                   reset_world, search_knowledge_base, send_reply, world)

MAX_STEPS = 10

SYSTEM = """You are a support triage agent.
For each work item:
1. Classify it with classify_item.
2. Search the knowledge base with search_knowledge_base.
3. Draft a reply with draft_reply.
4. Send the reply with send_reply.
Work through every item, then briefly summarize what you did."""

TOOLS = [classify_item, search_knowledge_base, draft_reply, send_reply]


def run(task):
    crash_after_emails(2)                              # 💥 the same crash as step 1
    try:
        support_workflow("support-001", task)
    except Crash:
        pass                                           # the process is dead. Restart it:

    answer = support_workflow("support-001", task)     # same id: resume, don't start over
    return f"{answer}\n\n{world()}"


def support_workflow(workflow_id, task):
    wf = Workflow(workflow_id)                         # opens the journal, if there is one
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": task},
    ]

    for turn in range(MAX_STEPS):
        message = wf.step(f"model-{turn}", model_turn, messages)
        messages.append(message)
        calls = tool_calls(message)
        if not calls:
            return message["content"]

        for call in calls:
            result = wf.step(f"tool-{call.id}", run_tool, call)
            messages.append(tool_result(call, result))
            pull_the_plug()                            # 💥 demo: where the crash lands

    return "Stopped: too many steps."


def model_turn(messages):
    """One LLM call. Returns a plain dict, so the journal can save it."""
    return chat(messages, TOOLS).message


def run_tool(call):
    by_name = {tool.__name__: tool for tool in TOOLS}
    return by_name[call.name](**call.args)


TASK = """Handle these work items:
- item-1 (customer_message): "I was charged twice and need help."
- item-2 (bug_report): "The export button fails on Safari."
- item-3 (sales_request): "Can you send pricing for 50 seats?\""""

if __name__ == "__main__":
    reset_world()
    print(run(TASK))
