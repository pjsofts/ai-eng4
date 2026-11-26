# Step 1 — Kill it mid-run
# The same brittle agent. This time the process dies after the 2nd email:
# Ctrl-C, out of memory, a deploy. Then we start it again.
#
# The messages list died with the process. All the agent can do is start
# over: every LLM call is paid for twice, and the customers it already
# emailed get the same email again. Retrying is not the same as recovering.
from llm import chat, tool_result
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
    crash_after_emails(2)                              # 💥 the plug comes out after email #2
    try:
        brittle_agent(task)
    except Crash:
        pass                                           # the process is dead. Restart it:

    answer = brittle_agent(task)                       # same task, empty memory
    return f"{answer}\n\n{world()}"


def brittle_agent(task):
    messages = [                                       # in memory: gone in a crash
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": task},
    ]
    by_name = {tool.__name__: tool for tool in TOOLS}

    for step in range(MAX_STEPS):
        reply = chat(messages, TOOLS)
        messages.append(reply.message)
        if not reply.tool_calls:
            return reply.text

        for call in reply.tool_calls:
            result = by_name[call.name](**call.args)
            messages.append(tool_result(call, result))
            pull_the_plug()                            # 💥 demo: where the crash lands

    return "Stopped: too many steps."


TASK = """Handle these work items:
- item-1 (customer_message): "I was charged twice and need help."
- item-2 (bug_report): "The export button fails on Safari."
- item-3 (sales_request): "Can you send pricing for 50 seats?\""""

if __name__ == "__main__":
    reset_world()
    print(run(TASK))
