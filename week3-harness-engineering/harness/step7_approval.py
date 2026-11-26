# Step 7 — Human in the loop
# issue_refund moves real money, so a person approves it first.
# The naive way, input() in the middle of the loop, holds the process open
# for hours or days. And when the process dies, the task dies with it.
#
# The harness way: the workflow SUSPENDS. It returns, and nothing is left
# running or in memory. The decision arrives whenever it arrives: send()
# writes it to the journal. Then the workflow runs again with the same id.
# Finished steps come back from the journal, recv() now has the answer,
# and the work goes on.
from agents import BILLING
from durable import Workflow, send
from llm import chat, tool_calls, tool_result
from tools import reset_world, world

MAX_STEPS = 10
NEEDS_APPROVAL = {"issue_refund"}       # tools a person must approve first
WAITING = "WAITING"
REJECTED = "A person did NOT approve this. Don't retry: tell the customer it needs a manual review."


def run(task):
    workflow_id = "refund-cus_88121"
    status = refund_workflow(workflow_id, task)        # runs until it needs a person
    if not status.startswith(WAITING):
        return status

    # Suspended. No loop, no thread, nothing in memory: the server could
    # restart now, and the person could answer next week.
    send(workflow_id, "approval", person_approves(status))

    answer = refund_workflow(workflow_id, task)        # resume from the journal
    return f"{answer}\n\n{world()}"


def person_approves(request):
    """In real life: a button in Slack or an admin page, clicked whenever."""
    answer = input(f"{request}\n\nApprove it? [y/n] ")
    return answer.strip().lower() == "y"


def refund_workflow(workflow_id, task):
    wf = Workflow(workflow_id)
    messages = [
        {"role": "system", "content": BILLING.system},
        {"role": "user", "content": task},
    ]

    for turn in range(MAX_STEPS):
        message = wf.step(f"model-{turn}", model_turn, messages)
        messages.append(message)
        calls = tool_calls(message)
        if not calls:
            return message["content"]

        for call in calls:
            if call.name in NEEDS_APPROVAL:
                approved = wf.recv("approval")         # None: nobody has answered yet
                if approved is None:
                    return f"{WAITING} for a person: {describe(call)}"     # suspend
                if not approved:
                    messages.append(tool_result(call, REJECTED))
                    continue
            result = wf.step(f"tool-{call.id}", run_tool, call)
            messages.append(tool_result(call, result))

    return "Stopped: too many steps."


def model_turn(messages):
    return chat(messages, BILLING.tools).message


def run_tool(call):
    by_name = {tool.__name__: tool for tool in BILLING.tools}
    return by_name[call.name](**call.args)


def describe(call):
    args = ", ".join(f"{key}={value!r}" for key, value in call.args.items())
    return f"{call.name}({args})"


TASK = "Customer cus_88121 was charged twice. Refund the duplicate charge."

if __name__ == "__main__":
    reset_world()
    print(run(TASK))
