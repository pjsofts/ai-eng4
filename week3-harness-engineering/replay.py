"""Replay mode: answers every model call without a key or a network.

Each step has a script: the replies a model gives for the example input,
one per turn. The tools still run for real: the sandbox really runs the
programs, emails really land in the outbox, the journal is really written.
Other inputs get a message asking you to switch to Live.
"""
import json
import re

from llm import Reply, ToolCall

NO_RECORDING = "(Replay has no recorded answer for this input. Switch to Live (M) to ask the model.)"


class Replay:
    def __init__(self, step):
        self.step = step.split("_")[0]
        self.ids = 0
        self.memory_turn = 0   # step 4 drops old turns, so it counts its own

    def chat(self, messages, tools=(), json_mode=False):
        script, turn = self.pick(messages)
        if script is None:
            return Reply(NO_RECORDING)
        if callable(script):
            return script(messages)
        if turn >= len(script):
            return Reply("Done.")
        return self.reply(script[turn])

    def reply(self, turn):
        """A script turn is a string (the answer) or a list of (tool, args)."""
        if isinstance(turn, str):
            return Reply(turn)
        calls = []
        for name, args in turn:
            self.ids += 1
            calls.append(ToolCall(f"call_{self.ids}", name, args))
        return Reply("", calls)

    def pick(self, messages):
        """(the script for this conversation, which turn of it), or (None, 0)."""
        system, user = messages[0]["content"], first_user_message(messages)
        turn = sum(1 for m in messages if m["role"] == "assistant")
        step = self.step

        if step in ("step0", "step1", "step2"):
            return (TRIAGE_THREE, turn) if "item-3 (sales_request)" in user else (None, 0)
        if step == "step3":
            return (CODE_MODE, turn) if "cus_88121" in user and "item-2" in user else (None, 0)
        if step == "step4":
            if system.startswith("You compress"):
                return summary_reply, 0
            if "item-5" not in user:
                return None, 0
            self.memory_turn += 1
            return MEMORY, self.memory_turn - 1
        if step == "step5":
            if "cus_88121" not in user:
                return None, 0
            if system.startswith("You are the billing"):
                return BILLING_AFTER_HANDOFF, turns_after_handoff(messages)
            return TRIAGE_HANDOFF, turn
        if step == "step6":
            if system.startswith("Split"):
                return ([PLAN], 0) if "cus_88121" in user else (None, 0)
            if system.startswith("You are a support lead"):
                return [WRITER_PARTIAL if "No findings from" in user else WRITER_FULL], 0
            for agent, script in INVESTIGATOR_SCRIPTS.items():
                if system.startswith(f"You are a {agent}"):
                    return script, turn
            return None, 0
        if step == "step7":
            if "cus_88121" not in user:
                return None, 0
            rejected = any(m["role"] == "tool" and m["content"].startswith("A person did NOT")
                           for m in messages)
            return (REFUND_REJECTED if rejected else REFUND_APPROVED), turn
        return None, 0


def first_user_message(messages):
    return next(m["content"] for m in messages if m["role"] == "user")


def turns_after_handoff(messages):
    start = max(i for i, m in enumerate(messages)
                if m["role"] == "tool" and m["content"].startswith("You are now the"))
    return sum(1 for m in messages[start:] if m["role"] == "assistant")


# ---------------------------------------------------------------- steps 0, 1, 2

DRAFT_1 = ("Sorry about the double charge! It is usually a duplicate authorization that "
           "drops off in 3-5 days. If it has already settled, we will refund it right away.")
DRAFT_2 = ("Thanks for the report. This is a known Safari bug (TICKET-4412). Until the fix "
           "ships, please use Chrome or the CSV export.")
DRAFT_3 = ("Team plans are $20 per seat per month, with a volume discount from 25 seats. "
           "I'm attaching the pricing PDF for 50 seats.")

TRIAGE_THREE = [
    [("classify_item", {"item_id": "item-1", "category": "billing"}),
     ("classify_item", {"item_id": "item-2", "category": "technical"}),
     ("classify_item", {"item_id": "item-3", "category": "sales"})],
    [("search_knowledge_base", {"query": "billing: charged twice"}),
     ("search_knowledge_base", {"query": "export button fails on Safari"}),
     ("search_knowledge_base", {"query": "pricing for 50 seats"})],
    [("draft_reply", {"item_id": "item-1", "message": DRAFT_1}),
     ("draft_reply", {"item_id": "item-2", "message": DRAFT_2}),
     ("draft_reply", {"item_id": "item-3", "message": DRAFT_3})],
    [("send_reply", {"item_id": "item-1", "draft_id": "draft-item-1"}),
     ("send_reply", {"item_id": "item-2", "draft_id": "draft-item-2"}),
     ("send_reply", {"item_id": "item-3", "draft_id": "draft-item-3"})],
    "All three items are handled. item-1 (billing): explained the double charge. "
    "item-2 (technical): sent the Safari workaround. item-3 (sales): sent 50-seat pricing. "
    "All three replies were sent.",
]


# ---------------------------------------------------------------- step 3

BUGGY_PROGRAM = '''charges = tools.get_charges("cus_88121")
groups = {}
for charge in charges:
    key = (charge["amount_cents"], charge["date"], charge["description"])
    groups[key] = groups.get(key, []) + [charge]
duplicates = [group for group in groups.values() if len(group) > 1]
result = {"duplicates": duplicates}'''

FIXED_PROGRAM = '''charges = tools.get_charges("cus_88121")
groups = {}
for charge in charges:
    key = (charge["amount"], charge["date"], charge["description"])
    groups[key] = groups.get(key, []) + [charge]
duplicates = [group for group in groups.values() if len(group) > 1]
result = {
    "duplicate_ids": [[c["id"] for c in group] for group in duplicates],
    "refund_dollars": sum(group[0]["amount"] for group in duplicates) / 100,
    "safari_article": tools.search_knowledge_base("export safari"),
}'''

CODE_MODE = [
    [("classify_item", {"item_id": "item-1", "category": "billing"}),
     ("classify_item", {"item_id": "item-2", "category": "technical"})],
    [("run_code", {"code": BUGGY_PROGRAM})],
    [("run_code", {"code": FIXED_PROGRAM})],
    [("draft_reply", {"item_id": "item-1", "message":
        "You were charged twice on 2026-05-01: ch_001 and ch_002 are the same Pro plan charge. "
        "The duplicate is $49.00, and it will be refunded."}),
     ("draft_reply", {"item_id": "item-2", "message": DRAFT_2})],
    [("send_reply", {"item_id": "item-1", "draft_id": "draft-item-1"}),
     ("send_reply", {"item_id": "item-2", "draft_id": "draft-item-2"})],
    "Done. item-1: one program found the duplicate (ch_001 = ch_002) and the refund: $49.00. "
    "Its first version had a bug (there is no 'amount_cents' field); the error came back and "
    "I fixed it. item-2: sent the Safari workaround (TICKET-4412).",
]


# ---------------------------------------------------------------- step 4

ITEMS = [
    ("item-1", "billing", "billing: charged twice", DRAFT_1),
    ("item-2", "technical", "export fails on Safari", DRAFT_2),
    ("item-3", "sales", "pricing for 50 seats", DRAFT_3),
    ("item-4", "technical", "login after password reset",
     "After a password reset, old sessions are signed out. Clear your cookies and sign in "
     "again. Still stuck? Reply and we'll send you a magic link."),
    ("item-5", "billing", "refund: when does it post",
     "Refunds post in 5-10 business days. As a Pro customer, we can expedite yours."),
]

MEMORY = []
for item, category, query, text in ITEMS:
    MEMORY += [
        [("classify_item", {"item_id": item, "category": category}),
         ("search_knowledge_base", {"query": query})],
        [("draft_reply", {"item_id": item, "message": text})],
        [("send_reply", {"item_id": item, "draft_id": f"draft-{item}"})],
    ]
MEMORY.append("All five items are done: each one classified, checked against the knowledge "
              "base, answered and sent.")


def summary_reply(messages):
    """The summarizer, done by hand: one line of facts per item."""
    prior, _, newer = messages[-1]["content"].partition("Newer work:")
    facts = {}
    for line in prior.splitlines():
        found = re.match(r"(item-\d): (.*)", line.strip())
        if found:
            facts[found[1]] = found[2].split(" · ")
    item = None
    for name, args in re.findall(r"(\w+)\((\{.*?\})\)", newer):
        args = json.loads(args)
        item = args.get("item_id", item)
        notes = facts.setdefault(item, [])
        notes.append({"classify_item": args.get("category"),
                      "search_knowledge_base": "KB checked",
                      "draft_reply": f"drafted draft-{item}",
                      "send_reply": "SENT"}.get(name, name))
    return Reply("\n".join(f"{key}: {' · '.join(value)}" for key, value in facts.items()))


# ---------------------------------------------------------------- step 5

VERIFY_PROGRAM = '''charges = tools.get_charges("cus_88121")
same = [c for c in charges if c["amount"] == 4900 and c["date"] == "2026-05-01"]
result = {"duplicate": same[-1]["id"], "amount_cents": same[-1]["amount"], "copies": len(same)}'''

FIND_PROGRAM = '''charges = tools.get_charges("cus_88121")
seen, duplicates = {}, []
for charge in charges:
    key = (charge["amount"], charge["date"])
    if key in seen:
        duplicates.append({"first": seen[key], "duplicate": charge["id"], "amount": charge["amount"]})
    seen[key] = charge["id"]
result = duplicates'''

CONFIRM = ("We found the duplicate charge (ch_002, $49.00) and refunded it. "
           "It will post in 5-10 business days. Sorry for the trouble!")

TRIAGE_HANDOFF = [
    [("classify_item", {"item_id": "item-1", "category": "billing"})],
    [("run_code", {"code": FIND_PROGRAM})],
    [("handoff", {"to": "billing",
                  "reason": "ch_002 duplicates ch_001 ($49.00). The customer needs a refund, "
                            "and only billing can move money."})],
]

BILLING_AFTER_HANDOFF = [
    [("run_code", {"code": VERIFY_PROGRAM})],
    [("issue_refund", {"customer_id": "cus_88121", "charge_id": "ch_002", "amount_cents": "4900"})],
    [("draft_reply", {"item_id": "item-1", "message": CONFIRM})],
    [("send_reply", {"item_id": "item-1", "draft_id": "draft-item-1"})],
    "Verified the duplicate myself (ch_002 = ch_001, $49.00), refunded ch_002, "
    "and sent the customer a confirmation.",
]


# ---------------------------------------------------------------- step 6

PLAN = json.dumps({"steps": [
    {"agent": "billing", "objective": "Customer cus_88121 says they were charged twice. "
                                      "Find the duplicate and the refund amount."},
    {"agent": "technical", "objective": "The export button is broken in Safari. "
                                        "Known bug? Workaround?"},
    {"agent": "sales", "objective": "Pricing for 50 seats on the Team plan."},
]})

INVESTIGATOR_SCRIPTS = {
    "billing": [
        [("get_charges", {"customer_id": "cus_88121"})],
        "Duplicate: ch_001 and ch_002, both $49.00 on 2026-05-01 (Pro plan, monthly). "
        "Recommend refunding ch_002: $49.00.",
    ],
    "technical": [
        [("search_knowledge_base", {"query": "export safari"})],
        "Known bug TICKET-4412: export fails on Safari. Workaround: Chrome, or the CSV export.",
    ],
    "sales": [
        [("search_knowledge_base", {"query": "pricing for a team plan"})],
        "Team plan: $20/seat/month, volume discount from 25 seats. For 50 seats: "
        "send the pricing PDF and offer a call.",
    ],
}

WRITER_FULL = ("Hi! Thanks for your patience. 1) Billing: you were charged twice on May 1 "
               "(ch_001 and ch_002). We're refunding the duplicate, $49.00. 2) Export: this is a "
               "known Safari bug (TICKET-4412). Until it's fixed, please use Chrome or the CSV "
               "export. 3) Pricing: Team plans are $20/seat/month with a volume discount from "
               "25 seats. I'm sending the 50-seat pricing PDF. Happy to set up a call!")

WRITER_PARTIAL = ("Hi! Thanks for your patience. 1) Billing: you were charged twice on May 1 "
                  "(ch_001 and ch_002). We're refunding the duplicate, $49.00. 2) Pricing: Team "
                  "plans are $20/seat/month with a volume discount from 25 seats. I'm sending the "
                  "50-seat pricing PDF. 3) The Safari export issue: our technical team is still "
                  "looking into it, and we'll follow up with you shortly.")


# ---------------------------------------------------------------- step 7

REFUND_START = [
    [("run_code", {"code": VERIFY_PROGRAM})],
    [("issue_refund", {"customer_id": "cus_88121", "charge_id": "ch_002", "amount_cents": "4900"})],
]

REFUND_APPROVED = REFUND_START + [
    [("draft_reply", {"item_id": "cus_88121", "message": CONFIRM})],
    [("send_reply", {"item_id": "cus_88121", "draft_id": "draft-cus_88121"})],
    "A person approved it. Refunded ch_002 ($49.00) and emailed the customer a confirmation.",
]

REFUND_REJECTED = REFUND_START + [
    [("draft_reply", {"item_id": "cus_88121", "message":
        "We found a possible duplicate charge (ch_002, $49.00). A member of our billing team "
        "will review it by hand and get back to you within one business day."})],
    [("send_reply", {"item_id": "cus_88121", "draft_id": "draft-cus_88121"})],
    "The refund was NOT approved, so no money moved. I told the customer it needs a manual review.",
]
