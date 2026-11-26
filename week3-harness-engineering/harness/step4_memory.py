# Step 4 — Memory and context hydration
# Steps 0-3 send the WHOLE conversation on every call. Five items in, the
# prompt has ballooned: slower, pricier, and the model gets worse as the
# signal drowns in old tool output.
#
# Now the loop keeps a list of TURNS (one model reply + its tool results).
# Every call gets a context built fresh (memory.py): the rules, the task,
# a running summary, and only the recent turns. When the turns pass a token
# budget, the oldest are folded into the summary.
from llm import chat, tool_result
from memory import MAX_CONTEXT_TOKENS, build_context, compact, estimate_tokens
from tools import (classify_item, draft_reply, reset_world, search_knowledge_base,
                   send_reply, world)

MAX_STEPS = 30

SYSTEM = """You are a support triage agent.
For each work item: classify it (classify_item), search the knowledge base
(search_knowledge_base), draft a reply (draft_reply), then send it (send_reply).
Handle the items ONE at a time: finish all four steps for an item before the
next. When every item is done, briefly summarize what you did."""

TOOLS = [classify_item, search_knowledge_base, draft_reply, send_reply]


def run(task):
    answer = memory_agent(task)
    return f"{answer}\n\n{world()}"


def memory_agent(task):
    turns = []          # the recent turns: each is [assistant message, tool results...]
    summary = ""        # everything older, compressed

    for step in range(MAX_STEPS):
        if estimate_tokens(turns) > MAX_CONTEXT_TOKENS:
            summary = compact(turns, summary)           # old turns -> the summary

        context = build_context(SYSTEM, task, summary, turns)
        reply = chat(context, TOOLS)                    # the model sees the context only
        if not reply.tool_calls:
            return reply.text

        turn = [reply.message]
        for call in reply.tool_calls:
            turn.append(tool_result(call, run_tool(call)))
        turns.append(turn)

    return "Stopped: too many steps."


def run_tool(call):
    by_name = {tool.__name__: tool for tool in TOOLS}
    return by_name[call.name](**call.args)


TASK = """Handle these work items:
- item-1 (billing): "I was charged twice this month."
- item-2 (bug_report): "The export button fails on Safari."
- item-3 (sales): "Can you send pricing for 50 seats?"
- item-4 (technical): "I can't log in after resetting my password."
- item-5 (billing): "When will my refund post?\""""

if __name__ == "__main__":
    reset_world()
    print(run(TASK))
