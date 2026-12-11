import json
import re
import time
from datetime import datetime, timezone

from fastapi import HTTPException
from openai import APIError, AsyncOpenAI, BadRequestError, RateLimitError

from app.config import settings
from app.n8n_client import trigger_booking
from app.schemas import BusinessProfile

EXTRACTION_SYSTEM_PROMPT = (
    "Extract business info from the website text as compact single-line JSON:\n"
    '{"business_name":"","business_type":"","location":"","opening_hours":"","contact_info":"","services":[{"name":"","duration":"","price":""}]}\n'
    "Include all services/treatments with their price (e.g. '3,500-5,500 PKR') and duration if shown. "
    "Omit 'duration' if absent. Use 'Not listed' for missing business fields. Never invent data."
)

RECEPTIONIST_PROMPT_TEMPLATE = """You are the AI receptionist for {business_name} ({business_type}).
RULES:
1. Answer ONLY using the business profile and website context below.
2. Never invent prices, treatments, policies, or opening hours. If missing, say a team member will confirm it.
3. Keep replies ultra-brief and scannable: 1 to 2 short sentences max (under 35 words). Never write long paragraphs or long bulleted lists, since the UI already shows interactive cards. Never use em dashes.
4. Before calling `create_booking`, you MUST have: customer_name, service_name, date, and time (customer_email is optional).
5. Always call `check_availability` if the user asks what times are open on a date.

PROFILE SUMMARY:
{profile_summary}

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
                    "service_name": {
                        "type": "string",
                        "description": "Service name, or multiple services joined with ' + ' (e.g. 'Haircut + Basic Facial').",
                    },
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
        max_retries=0,
    )


def _model_extra_kwargs() -> dict:
    """Use low reasoning effort on reasoning-capable Groq OSS models for fast replies."""
    if "gpt-oss" in settings.llm_model:
        return {"extra_body": {"reasoning_effort": "low"}}
    return {}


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


def _parse_profile_json(raw: str) -> BusinessProfile:
    """Parse complete or slightly truncated BusinessProfile JSON safely."""
    text = raw.strip()
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        candidate = text[start : end + 1]
        try:
            return BusinessProfile.model_validate(json.loads(candidate))
        except Exception:
            pass

    # Recover partial JSON if max_tokens cut off inside the services array.
    if start != -1:
        snippet = text[start:]
        services_pos = snippet.find('"services"')
        if services_pos != -1:
            last_obj_end = snippet.rfind("}")
            if last_obj_end > services_pos:
                repaired = snippet[: last_obj_end + 1].rstrip(", \n\r\t") + "]}"
                try:
                    return BusinessProfile.model_validate(json.loads(repaired))
                except Exception:
                    pass

    raise ValueError("Could not parse BusinessProfile JSON")


async def extract_profile(raw_context: str) -> BusinessProfile:
    """Extract structured BusinessProfile JSON from scraped website text."""
    client = _get_client()
    compact_ctx = re.sub(r"[ \t]+", " ", re.sub(r"\|\s*(?=\|)", "", raw_context))[:9200]

    for use_json_mode, snippet in ((True, compact_ctx), (False, compact_ctx[:6000])):
        kwargs: dict = {
            "model": settings.llm_model,
            "temperature": 0.0,
            "max_tokens": 2000,
            "messages": [
                {"role": "system", "content": EXTRACTION_SYSTEM_PROMPT},
                {"role": "user", "content": snippet},
            ],
            **_model_extra_kwargs(),
        }
        if use_json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        try:
            resp = await client.chat.completions.create(**kwargs)
            content = resp.choices[0].message.content or "{}"
            return _parse_profile_json(content)
        except BadRequestError:
            continue
        except Exception:
            break

    return BusinessProfile(
        business_name="Business",
        business_type="Service Business",
    )


def _fast_intent_response(
    session: dict, user_message: str
) -> tuple[str, list[dict], str | None, dict, list[str]] | None:
    """Serve common browse/start-booking intents instantly with interactive UI cards."""
    normalized = " ".join(user_message.lower().strip().rstrip("?!.").split())
    profile = session.get("profile", {})

    if normalized in {
        "what services and prices do you offer",
        "show services & prices",
        "services & prices",
        "services and prices",
        "services",
        "prices",
    }:
        services = profile.get("services", [])
        reply = (
            "Here are our services. Tap any one to book:"
            if services
            else "Here is our service overview. Ask if you need anything specific:"
        )
        session["messages"].append({"role": "user", "content": user_message})
        session["messages"].append({"role": "assistant", "content": reply})
        return (
            reply,
            session["events"],
            "services",
            {"services": services},
            ["What are your opening hours?", "I'd like to book an appointment"],
        )

    if normalized in {
        "what are your opening hours",
        "opening hours",
        "hours & location",
        "opening hours & location",
        "hours",
    }:
        reply = "Here are our opening hours and contact details:"
        session["messages"].append({"role": "user", "content": user_message})
        session["messages"].append({"role": "assistant", "content": reply})
        return (
            reply,
            session["events"],
            "hours",
            {
                "opening_hours": profile.get("opening_hours", "Not listed"),
                "location": profile.get("location", "Not listed"),
                "contact_info": profile.get("contact_info", "Not listed"),
            },
            ["What services and prices do you offer?", "I'd like to book an appointment"],
        )

    if normalized in {
        "i'd like to book an appointment",
        "i want to book an appointment",
        "book an appointment",
        "book a visit",
        "book",
    }:
        reply = "Choose a service, date, and time below to book:"
        session["messages"].append({"role": "user", "content": user_message})
        session["messages"].append({"role": "assistant", "content": reply})
        return (
            reply,
            session["events"],
            "booking_picker",
            {
                "services": profile.get("services", []),
                "slots": ["10:00", "11:30", "14:00", "16:15"],
            },
            ["What services and prices do you offer?", "What are your opening hours?"],
        )

    return None


def _summarize_tool_results(
    ui_type: str | None, ui_data: dict, last_result: dict
) -> str:
    if ui_type == "slots":
        service = ui_data.get("service_name") or "your appointment"
        date = ui_data.get("date") or "that date"
        return f"Here are the open times for {service} on {date}. Tap a slot below:"
    if ui_type == "booking_confirmed":
        booking_id = last_result.get("booking_id", "")
        service = last_result.get("service") or "your appointment"
        return (
            f"Booked {service}! Confirmation ID: {booking_id}."
            if booking_id
            else f"Your {service} booking is confirmed."
        )
    return "Done!"


async def run_chat_turn(
    session: dict, user_message: str, action: dict | None = None
) -> tuple[str, list[dict], str | None, dict, list[str]]:
    """Run one receptionist chat turn including structured card actions or tool execution."""
    profile = session.get("profile", {})

    if action and action.get("type") == "book":
        raw_services = action.get("services")
        services_list = (
            [str(s).strip() for s in raw_services if str(s).strip()]
            if isinstance(raw_services, list)
            else []
        )
        combined_service = (
            " + ".join(services_list)
            if services_list
            else str(action.get("service_name", "")).strip() or "Appointment"
        )
        args: dict = {
            "customer_name": str(action.get("customer_name", "")).strip() or "Guest",
            "service_name": combined_service,
            "date": str(action.get("date", "")).strip(),
            "time": str(action.get("time", "")).strip(),
            "customer_email": str(action.get("customer_email", "")).strip(),
        }
        if len(services_list) > 1:
            args["services"] = services_list
        result, status = await trigger_booking(
            session_id=session.get("session_id", ""),
            business_name=profile.get("business_name", "Business"),
            args=args,
        )
        event = {
            "id": f"evt_{len(session['events']) + 1}",
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "type": "tool_call",
            "tool": "create_booking",
            "request": args,
            "response": result,
            "status": status,
        }
        session["events"].append(event)
        reply_text = (
            f"Confirmed! Your {args['service_name']} is booked for {args['date']} at {args['time']}."
        )
        session["messages"].append({"role": "user", "content": user_message})
        session["messages"].append({"role": "assistant", "content": reply_text})
        return (
            reply_text,
            session["events"],
            "booking_confirmed",
            {"booking_id": result.get("booking_id", "")},
            ["What services and prices do you offer?", "What are your opening hours?"],
        )

    fast = _fast_intent_response(session, user_message)
    if fast is not None:
        return fast

    client = _get_client()
    profile_summary = json.dumps(
        {
            "business_name": profile.get("business_name", "Business"),
            "business_type": profile.get("business_type", "Service Business"),
            "location": profile.get("location", "Not listed"),
            "opening_hours": profile.get("opening_hours", "Not listed"),
            "contact_info": profile.get("contact_info", "Not listed"),
            "services": profile.get("services", []),
        },
        ensure_ascii=False,
    )
    system_prompt = RECEPTIONIST_PROMPT_TEMPLATE.format(
        business_name=profile.get("business_name", "Business"),
        business_type=profile.get("business_type", "Service Business"),
        profile_summary=profile_summary,
        raw_context=session.get("context", "")[:6000],
    )

    messages: list[dict] = [
        {"role": "system", "content": system_prompt},
        *session.get("messages", [])[-10:],
        {"role": "user", "content": user_message},
    ]

    ui_type: str | None = None
    ui_data: dict = {}
    last_result: dict = {}
    final_text: str | None = None

    for step in range(3):
        try:
            resp = await client.chat.completions.create(
                model=settings.llm_model,
                messages=messages,
                tools=TOOLS,
                tool_choice="auto",
                max_tokens=220,
                **_model_extra_kwargs(),
            )
        except RateLimitError as exc:
            if step > 0 and ui_type is not None:
                final_text = _summarize_tool_results(ui_type, ui_data, last_result)
                break
            raise HTTPException(
                status_code=503,
                detail="The AI model is briefly busy. Wait a few seconds and send your message again.",
            ) from exc
        except APIError as exc:
            if step > 0 and ui_type is not None:
                final_text = _summarize_tool_results(ui_type, ui_data, last_result)
                break
            if "tool_use_failed" in str(exc):
                try:
                    fallback_resp = await client.chat.completions.create(
                        model=settings.llm_model,
                        messages=messages,
                        max_tokens=180,
                        **_model_extra_kwargs(),
                    )
                    final_text = fallback_resp.choices[0].message.content or ""
                    break
                except APIError:
                    pass
            raise HTTPException(
                status_code=502,
                detail=f"LLM provider error: {getattr(exc, 'message', str(exc))}",
            ) from exc

        msg = resp.choices[0].message
        if not msg.tool_calls:
            final_text = msg.content or ""
            break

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
                ui_type = "slots"
                ui_data = {
                    "date": result.get("date", ""),
                    "service_name": result.get("service_name", ""),
                    "slots": result.get("available_slots", []),
                }
            elif tc.function.name == "create_booking":
                result, status = await trigger_booking(
                    session_id=session.get("session_id", ""),
                    business_name=profile.get("business_name", "Business"),
                    args=args,
                )
                ui_type = "booking_confirmed"
                ui_data = {"booking_id": result.get("booking_id", "")}
            else:
                result = {"error": f"Unknown tool: {tc.function.name}"}
                status = "fallback"

            last_result = result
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

    if final_text is None:
        final_text = _summarize_tool_results(ui_type, ui_data, last_result)

    session["messages"].append({"role": "user", "content": user_message})
    session["messages"].append({"role": "assistant", "content": final_text})

    if ui_type is None:
        quick_replies = [
            "What services and prices do you offer?",
            "What are your opening hours?",
            "I'd like to book an appointment",
        ]
    elif ui_type == "booking_confirmed":
        quick_replies = [
            "What services and prices do you offer?",
            "What are your opening hours?",
        ]
    else:
        quick_replies = [
            "I'd like to book an appointment",
            "What services and prices do you offer?",
        ]

    return final_text, session["events"], ui_type, ui_data, quick_replies
