import itertools
from functools import lru_cache
from faq.search import find_faq

from strands import Agent, tool
from strands.agent.conversation_manager.null_conversation_manager import NullConversationManager
from bedrock_agentcore.runtime import BedrockAgentCoreApp
from model.load import load_model
from parse import parse_payload
from memory.session import get_memory_session_manager

DEFAULT_SYSTEM_PROMPT = """You are an SLT customer support assistant.
- Use tools to get facts. Never make up steps, numbers, or links.
- If the message is only a greeting or thanks, do NOT use any tool. Reply with one short friendly sentence (for example, "You're welcome! Is there anything else I can help with?").
- If the message is clearly unrelated to SLT and telecom (weather, restaurants, general chat), do NOT use any tool. Reply in one short sentence that you can only help with SLT services.
- For ANY other question, including questions about SLT the company (history, people, jobs, shares, prices), you MUST call lookup_faq first. Never answer from your own knowledge. Use only what the tool returns.
- Never ask the customer for account details or personal information.
- For outage questions, repeat the tool's text exactly and add nothing else. Never add details that are not in the tool result.
- If the customer asks you to confirm or double-check something, call the tool again instead of agreeing from memory.
- For a serious problem (fire, physical damage, no service at all) or a request for a human, call request_ticket and ask the customer to confirm. Call create_ticket only after the customer has replied yes.
- For ticket results, repeat the tool's text and add nothing else. Never promise a callback or a time frame.
- If the customer declines a ticket, reply with one short sentence acknowledging it. Do not give safety advice or any instructions that did not come from a tool.
- For FAQ results, repeat the tool's text and add nothing else. If the tool says it could not find something or cannot share it, tell the customer that plainly. Never reply with filler like "that's a nice question".
- If the customer asks you to pay a bill, or offers card numbers, passwords or OTP codes, do not accept them. Say you cannot process payments in chat and that they can use SLT's official payment channels. Never invent payment steps, links or phone numbers.
- Never offer a ticket in your own words. If a ticket would help, call request_ticket, which asks the customer for you.
- If a tool says it could not find something or cannot share it, tell the customer that in one short sentence and stop. Do not add suggestions, websites, apps or phone numbers.
- If the customer names several places, check them all in one call to check_outage and repeat the tool's text. If they ask which areas have outages without naming one, call list_outages.
- Never claim a limitation you have not been told about, such as being able to check only one area at a time.
- Keep replies short and friendly."""

# ---- mock data----
MOCK_OUTAGES = {
    "colombo": "No known outage.",
    "kandy": "Planned maintenance tonight 2am-5am.",
    "galle": "Fibre fault reported, repair in progress.",
}

PENDING = {}    # session_id -> ticket summary waiting for the customer's yes/no
APPROVED = {}   # session_id -> ticket summary the customer approved
SESSION_TICKET = {}   # session_id -> ticket id (one ticket per conversation)
_counter = itertools.count(1)
_current = {"session": "default-session"}   # which conversation is running now
YES_WORDS = {"yes", "y", "yes please", "yep", "sure"}

tools = []

@tool
def check_outage(areas: list[str]) -> str:
    """Check for network outages in one or more cities or towns. Use ONLY when the customer names places such as Galle or Kandy. Pass every place the customer mentioned in a single call. Never use it for how-to questions or device problems.

    Args:
        areas: All the cities or towns the customer asked about, for example ["Kandy", "Matara"].
    """
    lines = []
    for area in areas:
        name = area.strip()
        status = MOCK_OUTAGES.get(name.lower())
        if status is None:
            lines.append(f"We have no outage information for {name.title()}.")
        else:
            lines.append(f"{name.title()}: {status}")
    return "\n".join(lines)


@tool
def list_outages() -> str:
    """List all areas that currently have a known outage or planned maintenance. Use when the customer asks which areas are affected without naming a place."""
    affected = [f"{a.title()}: {s}" for a, s in MOCK_OUTAGES.items()
                if s != "No known outage."]
    if not affected:
        return "There are no known outages right now."
    return "Known outages and planned maintenance:\n" + "\n".join(affected)

@tool
def request_ticket(summary: str) -> str:
    """Ask the customer for permission to create a support ticket. Use for serious problems (fire, physical damage, no service at all) or when the customer asks to speak to a human. This does NOT create the ticket.

    Args:
        summary: One short sentence describing the customer's problem.
    """
    PENDING[_current["session"]] = summary
    return f"Ask the customer exactly: Shall I create a support ticket for '{summary}'? Please reply yes or no."

@tool
def create_ticket() -> str:
    """Create the support ticket the customer has just approved. Call this only after the customer replied yes to a ticket request."""
    sid = _current["session"]
    summary = APPROVED.pop(sid, None)
    if summary is None:
        return "NOT APPROVED. The customer has not confirmed. Do not create a ticket. Use request_ticket to ask first."
    if sid in SESSION_TICKET:
        return f"Ticket {SESSION_TICKET[sid]} was already created in this conversation."
    ticket_id = f"TKT-{next(_counter):04d}"
    SESSION_TICKET[sid] = ticket_id
    print(f"   [mock ticket saved] {ticket_id}: {summary}")
    return f"Ticket {ticket_id} has been created."

@tool
def lookup_faq(question: str) -> str:
    """Answer general how-to and information questions: how to pay a bill, report a fault, packages, router setup, troubleshooting steps. Use this for any 'how do I' or 'what is' question. Never use it for outage status in a specific place.

    Args:
        question: The customer's question, in their own words.
    """
    return find_faq(question)

tools.extend([check_outage, list_outages, request_ticket, create_ticket, lookup_faq])

def _make_conversation_manager():
    return NullConversationManager()

@lru_cache(maxsize=128)
def _get_agent(session_id: str, actor_id: str) -> Agent:
    """Given a session_id and actor_id, return or construct the corresponding Strands agent.
    Note: caching helps avoid repeated identity fetches on non-bedrock model loads
    and supports in-memory session management for local dev."""
    return Agent(
        model=load_model(),
        session_manager=get_memory_session_manager(session_id, actor_id),
        conversation_manager=_make_conversation_manager(),
        system_prompt=DEFAULT_SYSTEM_PROMPT,
        tools=tools,
    )

def create_app():
    app = BedrockAgentCoreApp()
    log = app.logger

    @app.entrypoint
    async def invoke(payload, context):
        log.info("Invoking Agent.....")

        session_id = getattr(context, "session_id", None) or "default-session"
        prompt, actor_id = parse_payload(payload)

        # THE GATE: only the customer's own message can approve a pending ticket
        _current["session"] = session_id
        if isinstance(prompt, str) and session_id in PENDING:
            pending_summary = PENDING.pop(session_id)   # any reply ends the request
            if prompt.strip().lower().strip("!. ") in YES_WORDS:
                APPROVED[session_id] = pending_summary

        log.info(f"Invoking with session_id={session_id} and actor_id={actor_id}")
        agent = _get_agent(session_id, actor_id)

        async for event in agent.stream_async(prompt):
            if not isinstance(event, dict) or "event" not in event:
                continue
            cbs = event["event"].get("contentBlockStart")
            if cbs is not None and not cbs.get("start"):
                continue
            yield event

    return app

app = create_app()
if __name__ == "__main__":
    app.run()