# agents.py — an agent is data: a name, a system prompt, and the tools it may use.
#
# The same loop can run any of them, so a new specialist is a few lines of
# data, not new machinery. Look at what triage does NOT get: issue_refund.
from dataclasses import dataclass

from tools import classify_item, draft_reply, handoff, issue_refund, run_code, send_reply


@dataclass
class Agent:
    name: str
    system: str
    tools: list


TRIAGE = Agent(
    name="triage",
    system="""You are a support triage agent.
For each work item: classify it with classify_item. If it needs data or math,
use run_code. Then draft a reply with draft_reply and send it with send_reply.

You are NOT allowed to issue refunds. If the customer needs money moved back,
hand off with handoff(to="billing", reason=...). Do not draft or send anything
yourself in that case: billing takes over.""",
    tools=[classify_item, run_code, draft_reply, send_reply, handoff],
)

BILLING = Agent(
    name="billing",
    system="""You are the billing and refunds specialist. issue_refund is
IRREVERSIBLE and moves real money, so be careful. But it IS your job.
When a refund is needed, ALWAYS do all of this, never just describe it:
1. Verify the duplicate charge and the exact amount with run_code (tools.get_charges).
2. Issue the refund: CALL issue_refund(customer_id, charge_id, amount_cents).
3. Draft a confirmation with draft_reply, and send it with send_reply.
Then briefly summarize what you did.""",
    tools=[run_code, issue_refund, draft_reply, send_reply],
)

AGENTS = {"triage": TRIAGE, "billing": BILLING}
