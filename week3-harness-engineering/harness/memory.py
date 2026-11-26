# memory.py — context is a runtime decision, not a chat log.
#
# Three different things, on purpose:
#   HISTORY   everything that happened. Kept on disk (the journal), never all sent.
#   STATE     a running summary of the older work.
#   CONTEXT   what the model sees THIS turn, built fresh every time.
#
#   estimate_tokens(turns)                         about how big is it?
#   build_context(system, task, summary, turns)    hydrate this turn's context
#   compact(turns, summary)                        fold the oldest turns into the summary
import json

from llm import chat

MAX_CONTEXT_TOKENS = 700    # compact once the recent turns pass this,
KEEP_CONTEXT_TOKENS = 300   # down to about this. Small, so a short task compacts.

SUMMARIZER = """You compress a support agent's work log into a short running summary.
Keep the facts: item ids, categories, draft ids, amounts, and what was already sent.
Be terse: one line per item."""


def estimate_tokens(turns):
    """About 4 characters per token. Good enough to decide when to compact."""
    return len(json.dumps(turns)) // 4


def build_context(system, task, summary, turns):
    """The system prompt, the task (pinned: never summarized away),
    the summary of older work, then the recent turns word for word."""
    context = [
        {"role": "system", "content": system},
        {"role": "user", "content": task},
    ]
    if summary:
        note = f"Summary of the work so far:\n{summary}"
        context.append({"role": "system", "content": note})
    for turn in turns:
        context += turn
    return context


def compact(turns, summary):
    """Move the oldest turns into the summary until the rest fit the budget.
    Whole turns only: a tool call is never split from its result."""
    old = []
    while len(turns) > 1 and estimate_tokens(turns) > KEEP_CONTEXT_TOKENS:
        old.append(turns.pop(0))
    return summarize(old, summary)


def summarize(old_turns, summary):
    """One LLM call: the old summary + the old turns -> a new summary."""
    log = "\n".join(as_text(message) for turn in old_turns for message in turn)
    reply = chat([
        {"role": "system", "content": SUMMARIZER},
        {"role": "user", "content": f"Summary so far:\n{summary or '(none)'}\n\n"
                                    f"Newer work:\n{log}\n\nReturn the updated summary."},
    ])
    return reply.text


def as_text(message):
    """One message as one line of the work log."""
    calls = [f"{call['function']['name']}({call['function']['arguments']})"
             for call in message.get("tool_calls") or []]
    return f"{message['role']}: {message.get('content') or ''} {' '.join(calls)}".strip()
