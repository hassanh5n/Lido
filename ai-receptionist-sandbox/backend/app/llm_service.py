import json
import time
from datetime import datetime, timezone

from fastapi import HTTPException
from openai import APIError, AsyncOpenAI

from app.config import settings
from app.n8n_client import trigger_booking
from app.schemas import BusinessProfile

EXTRACTION_SYSTEM_PROMPT = (
    "You extract structured business information strictly from website text. "
    "Return ONLY valid JSON with these exact keys:\n"
    "{\n"
    '  "business_name": "string",\n'
    '  "business_type": "string",\n'
    '  "location": "string (or \'Not listed\')",\n'
    '  "opening_hours": "string (or \'Not listed\')",\n'
    '  "contact_info": "string (or \'Not listed\')",\n'
    '  "services": [\n'
    '    { "name": "string", "duration": "string (or \'Not listed\')", "price": "string (or \'Not listed\')" }\n'
    "  ]\n"
    "}\n"
    "Never invent prices, durations, or opening hours—use 'Not listed' if absent."
)

RECEPTIONIST_PROMPT_TEMPLATE = """You are the AI receptionist for {business_name} ({business_type}).
RULES:
1. Answer questions ONLY using the website context provided below.
2. Never invent prices, treatments, policies, or opening hours. If information is missing, politely state that a team member will confirm it.
3. Be concise, warm, and helpful (2-3 sentences max per reply).
4. Before calling `create_booking`, you MUST collect: customer_name, service_name, date, and time (customer_email is optional—ask if they want a sample confirmation email).
5. Always call `check_availability` before confirming a slot if the user asks what times are open.

WEBSITE CONTEXT:
{raw_context}"""

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "check_availability",
            "description": "Check open appointment slots for a given date and service.",
            "parameters": {
                "type": "object",
                "properties": {
                    "date": {
                        "type": "string",
                        "description": "Requested appointment date (e.g. 2026-12-11 or Friday).",
                    },
                    "service_name": {
                        "type": "string",
                        "description": "Name of the requested service or treatment.",
                    },
                },
                "required": ["date", "service_name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_booking",
            "description": "Create a demo appointment booking via the n8n workflow.",
            "parameters": {
                "type": "object",
                "properties": {
                    "customer_name": {"type": "string"},
                    "service_name": {"type": "string"},
                    "date": {"type": "string"},
                    "time": {"type": "string"},
                    "customer_email": {
                        "type": "string",
                        "description": "Optional customer email for booking confirmation.",
                    },
                },
                "required": ["customer_name", "service_name", "date", "time"],
            },
        },
    },
]


def _get_client() -> AsyncOpenAI:
    return AsyncOpenAI(
        api_key=settings.llm_api_key or "not-configured",
        base_url=settings.llm_base_url,
    )


def _check_availability(args: dict) -> tuple[dict, str]:
    start = time.perf_counter()
    slots = ["10:00", "11:30", "14:00", "16:15"]
    result = {
        "date": args.get("date", ""),
        "service_name": args.get("service_name", ""),
        "available_slots": slots,
        "workflow_ms": int((time.perf_counter() - start) * 1000),
    }
    return result, "success"


async def extract_profile(raw_context: str) -> BusinessProfile:
    """Extract structured BusinessProfile JSON from scraped website text."""
    client = _get_client()
    try:
        resp = await client.chat.completions.create(
            model=settings.llm_model,
            response_format={"type": "json_object"},
            temperature=0.1,
            messages=[
                {"role": "system", "content": EXTRACTION_SYSTEM_PROMPT},
                {"role": "user", "content": raw_context},
            ],
        )
        content = resp.choices[0].message.content or "{}"
        data = json.loads(content)
        return BusinessProfile.model_validate(data)
    except Exception:
        return BusinessProfile(
            business_name="Business",
            business_type="Service Business",
        )


async def run_chat_turn(session: dict, user_message: str) -> tuple[str, list[dict]]:
    """Run one receptionist chat turn including optional tool execution."""
    client = _get_client()
    profile = session.get("profile", {})
    system_prompt = RECEPTIONIST_PROMPT_TEMPLATE.format(
        business_name=profile.get("business_name", "Business"),
        business_type=profile.get("business_type", "Service Business"),
        raw_context=session.get("context", ""),
    )

    messages: list[dict] = [
        {"role": "system", "content": system_prompt},
        *session.get("messages", []),
        {"role": "user", "content": user_message},
    ]

    try:
        resp = await client.chat.completions.create(
            model=settings.llm_model,
            messages=messages,
            tools=TOOLS,
            tool_choice="auto",
        )
    except APIError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"LLM provider error: {getattr(exc, 'message', str(exc))}",
        ) from exc
    msg = resp.choices[0].message

    if not msg.tool_calls:
        reply_text = msg.content or ""
        session["messages"].append({"role": "user", "content": user_message})
        session["messages"].append({"role": "assistant", "content": reply_text})
        return reply_text, session["events"]

    assistant_msg: dict = {
        "role": "assistant",
        "tool_calls": [
            {
                "id": tc.id,
                "type": "function",
                "function": {
                    "name": tc.function.name,
                    "arguments": tc.function.arguments,
                },
            }
            for tc in msg.tool_calls
        ],
    }
    if msg.content:
        assistant_msg["content"] = msg.content
    messages.append(assistant_msg)

    for tc in msg.tool_calls:
        try:
            args = json.loads(tc.function.arguments or "{}")
            if not isinstance(args, dict):
                args = {}
        except json.JSONDecodeError:
            args = {}

        if tc.function.name == "check_availability":
            result, status = _check_availability(args)
        elif tc.function.name == "create_booking":
            result, status = await trigger_booking(
                session_id=session.get("session_id", ""),
                business_name=profile.get("business_name", "Business"),
                args=args,
            )
        else:
            result = {"error": f"Unknown tool: {tc.function.name}"}
            status = "fallback"

        event = {
            "id": f"evt_{len(session['events']) + 1}",
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "type": "tool_call",
            "tool": tc.function.name,
            "request": args,
            "response": result,
            "status": status,
        }
        session["events"].append(event)
        messages.append(
            {
                "role": "tool",
                "tool_call_id": tc.id,
                "content": json.dumps(result),
            }
        )

    try:
        final_resp = await client.chat.completions.create(
            model=settings.llm_model,
            messages=messages,
        )
    except APIError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"LLM provider error: {getattr(exc, 'message', str(exc))}",
        ) from exc
    final_text = final_resp.choices[0].message.content or "Done!"

    session["messages"].append({"role": "user", "content": user_message})
    session["messages"].append({"role": "assistant", "content": final_text})

    return final_text, session["events"]
