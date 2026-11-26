# Step 5 — Routing and handoffs
# Usually one capable agent is enough. A handoff earns its keep for
# LEAST PRIVILEGE: triage can talk about a refund, but it can't issue one.
# Only the billing specialist has issue_refund (agents.py).
#
# The loop runs whichever agent is driving. When the model calls `handoff`,
# the harness doesn't run a tool: it switches the driver and keeps the
# conversation. Control moves sideways, from one agent to another.
from agents import AGENTS, TRIAGE
from llm import chat, tool_result
from tools import reset_world, world

MAX_STEPS = 12


def run(task):
    answer = run_agents(task)
    return f"{answer}\n\n{world()}"


def run_agents(task):
    agent = TRIAGE                                        # who is driving right now
    messages = [
        {"role": "system", "content": agent.system},
        {"role": "user", "content": task},
    ]

    for step in range(MAX_STEPS):
        reply = chat(messages, agent.tools)               # this agent's tools only
        messages.append(reply.message)
        if not reply.tool_calls:
            return reply.text

        for call in reply.tool_calls:
            if call.name == "handoff":                    # the harness catches it
                agent = take_handoff(agent, call)
                messages[0] = {"role": "system", "content": agent.system}
                result = (f"You are now the {agent.name} specialist. "
                          "Take over and FINISH the task: call the tools you need.")
            else:
                result = run_tool(agent, call)
            messages.append(tool_result(call, result))

    return "Stopped: too many steps."


def take_handoff(current, call):
    """Switch the driver. Same conversation, new system prompt, new tools."""
    return AGENTS[call.args["to"]]


def run_tool(agent, call):
    """Run a tool, but only one THIS agent was given. Least privilege, in code."""
    by_name = {tool.__name__: tool for tool in agent.tools}
    if call.name not in by_name:
        return f"Error: the {agent.name} agent has no tool called {call.name}"
    return by_name[call.name](**call.args)


TASK = ("item-1: Customer cus_88121 says they were charged twice and wants "
        "the duplicate charge refunded. Sort it out.")

if __name__ == "__main__":
    reset_world()
    print(run(TASK))
