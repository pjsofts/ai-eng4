# Step 0 — The brittle agent
# A while loop with an LLM in the middle. It works in a demo, and every
# line of it is a production problem waiting to happen:
#
#   · messages lives in memory              → a crash loses everything   (step 1, 2)
#   · tools run the moment the model asks   → send_reply just fires      (step 3, 7)
#   · messages only grows                   → the context bloats         (step 4)
#   · one agent does everything             → no least privilege         (step 5, 6)
from llm import chat, tool_result
from tools import (classify_item, draft_reply, reset_world, search_knowledge_base,
                   send_reply, world)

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
    answer = brittle_agent(task)
    return f"{answer}\n\n{world()}"


def brittle_agent(task):
    messages = [                                       # ALL the state: one list, in memory
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": task},
    ]
    by_name = {tool.__name__: tool for tool in TOOLS}

    for step in range(MAX_STEPS):
        reply = chat(messages, TOOLS)                  # think
        messages.append(reply.message)
        if not reply.tool_calls:
            return reply.text                          # no tools: the answer

        for call in reply.tool_calls:                  # act: no checks, no approval
            result = by_name[call.name](**call.args)
            messages.append(tool_result(call, result)) # observe

    return "Stopped: too many steps."


TASK = """Handle these work items:
- item-1 (customer_message): "I was charged twice and need help."
- item-2 (bug_report): "The export button fails on Safari."
- item-3 (sales_request): "Can you send pricing for 50 seats?\""""

if __name__ == "__main__":
    reset_world()
    print(run(TASK))
