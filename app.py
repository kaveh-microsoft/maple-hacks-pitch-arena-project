"""Customer Simulator — FastAPI application."""

import base64
import json
import logging
import os
import secrets
import uuid
from pathlib import Path

from fastapi import FastAPI, Form, Request, UploadFile, File
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

from config import validate_env
from engine.conversation import ConversationManager
from engine.document_loader import load_all_documents
from engine.scenario_loader import load_all_scenarios
from engine.assessor import generate_assessment
from prompts.customer_system import DIFFICULTY_PROFILES

# ---------------------------------------------------------------------------
# App setup
# ---------------------------------------------------------------------------

app = FastAPI(title="Pitch Arena")
app.add_middleware(
    SessionMiddleware,
    secret_key=os.getenv("SESSION_SECRET", secrets.token_hex(32)),
)
app.mount(
    "/static", StaticFiles(directory=Path(__file__).parent / "static"), name="static"
)
app.mount(
    "/images", StaticFiles(directory=Path(__file__).parent / "images"), name="images"
)
templates = Jinja2Templates(directory=Path(__file__).parent / "templates")

IMAGES_DIR = Path(__file__).parent / "images"

# In-memory session store (fine for hackathon single-user use)
_sessions: dict[str, dict] = {}

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

SCENARIO_IMAGE_MAP = {
    "cost_anxiety_late": "budget-buyer",
    "executive_timeline": "impatient-executive",
    "government_ambiguous_authority": "government",
    "multi_stakeholder": "committee",
    "security_gatekeeper": "security",
    "trust_erosion_messaging": "technologist",
}

AVATAR_COLORS = [
    "#0078D4",
    "#107C10",
    "#5B5FC7",
    "#C43501",
    "#008575",
    "#835B00",
    "#B4009E",
    "#004E8C",
]

INDUSTRY_ICONS = {
    "software": "💻",
    "saas": "💻",
    "healthcare": "🏥",
    "health": "🏥",
    "government": "🏛️",
    "public sector": "🏛️",
    "transport": "🚛",
    "logistics": "🚛",
    "freight": "🚛",
    "insurance": "🛡️",
    "security": "🛡️",
    "financial": "💳",
    "fintech": "💳",
    "banking": "💳",
    "payments": "💳",
}

TRUST_COLORS = {
    "champion": ("#107C10", "Champion", "success"),
    "engaged": ("#22C55E", "Engaged", "success"),
    "neutral": ("#F59E0B", "Neutral", "warning"),
    "skeptical": ("#F97316", "Skeptical", "warning"),
    "hostile": ("#EF4444", "Hostile", "danger"),
    "disengaged": ("#DC2626", "Disengaged", "danger"),
}

DIFFICULTY_OPTIONS = {
    "easy": {
        "label": "Rookie",
        "icon": "🟢",
        "desc": "Patient and forgiving. Trust gains are generous, losses are mild.",
    },
    "medium": {
        "label": "Contender",
        "icon": "🟡",
        "desc": "Professional and balanced. Trust moves at a realistic pace. Good for serious practice.",
    },
    "hard": {
        "label": "Gauntlet",
        "icon": "🔴",
        "desc": "Demanding and unforgiving. A few bad answers end the meeting.",
    },
}


def _get_industry_icon(industry: str) -> str:
    for keyword, icon in INDUSTRY_ICONS.items():
        if keyword in industry.lower():
            return icon
    return "🏢"


def _get_initials(name: str) -> str:
    parts = name.split()
    return (parts[0][0] + parts[-1][0]) if len(parts) >= 2 else name[0:2].upper()


def _get_persona_image_b64(scenario_id: str, difficulty: str) -> str | None:
    prefix = SCENARIO_IMAGE_MAP.get(scenario_id)
    if not prefix:
        return None
    path = IMAGES_DIR / f"{prefix}-{difficulty}.png"
    if not path.exists():
        return None
    return base64.b64encode(path.read_bytes()).decode()


def _get_trust_band(trust: int, game_over_threshold: int) -> str:
    if trust >= 90:
        return "champion"
    elif trust >= 60:
        return "engaged"
    elif trust >= 40:
        return "neutral"
    elif trust >= 25:
        return "skeptical"
    elif trust >= game_over_threshold:
        return "hostile"
    else:
        return "disengaged"


def _trust_bar_context(state: dict, difficulty: str) -> dict:
    diff = DIFFICULTY_PROFILES[difficulty]
    trust = state.get("trust_level", 50)
    band = _get_trust_band(trust, diff["game_over_threshold"])
    color, label, badge_cls = TRUST_COLORS[band]
    turn = state.get("_turn", 0)
    return {
        "trust_level": trust,
        "trust_color": color,
        "trust_label": label,
        "trust_badge_cls": badge_cls,
        "turn": turn,
    }


def _get_session(request: Request) -> dict:
    sid = request.session.get("sid")
    if sid and sid in _sessions:
        return _sessions[sid]
    return {}


def _set_session(request: Request, data: dict):
    sid = request.session.get("sid")
    if not sid:
        sid = uuid.uuid4().hex
        request.session["sid"] = sid
    _sessions[sid] = data


def _scenario_cards(scenarios, difficulty: str):
    cards = []
    for i, s in enumerate(scenarios.values()):
        prefix = SCENARIO_IMAGE_MAP.get(s.id)
        # Build image URLs per difficulty so the template can embed them as data attrs
        images = {}
        if prefix:
            for d in ("easy", "medium", "hard"):
                p = IMAGES_DIR / f"{prefix}-{d}.png"
                if p.exists():
                    images[d] = f"/images/{prefix}-{d}.png"
        cards.append(
            {
                "id": s.id,
                "title": s.title,
                "subtitle": s.subtitle,
                "customer_name": s.customer.name,
                "customer_role": s.customer.role,
                "company_name": s.customer.company.name,
                "industry": s.customer.company.industry,
                "industry_icon": _get_industry_icon(s.customer.company.industry),
                "initials": _get_initials(s.customer.name),
                "color": AVATAR_COLORS[i % len(AVATAR_COLORS)],
                "image_url": images.get(difficulty),
                "image_easy": images.get("easy", ""),
                "image_medium": images.get("medium", ""),
                "image_hard": images.get("hard", ""),
            }
        )
    return cards


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@app.get("/", response_class=HTMLResponse)
async def setup_page(request: Request):
    errors = validate_env()
    if errors:
        return templates.TemplateResponse(
            request, "error.html", context={"errors": errors}
        )

    scenarios = load_all_scenarios()
    difficulty = "medium"
    cards = _scenario_cards(scenarios, difficulty)

    return templates.TemplateResponse(
        request,
        "setup.html",
        context={
            "difficulties": DIFFICULTY_OPTIONS,
            "selected_difficulty": difficulty,
            "scenarios": cards,
            "errors": [],
        },
    )


@app.get("/scenarios", response_class=HTMLResponse)
async def scenarios_partial(request: Request, difficulty: str = "medium"):
    """Return scenario cards HTML for the given difficulty (HTMX partial)."""
    scenarios = load_all_scenarios()
    cards = _scenario_cards(scenarios, difficulty)
    return templates.TemplateResponse(
        request,
        "partials/scenario_cards.html",
        context={"scenarios": cards},
    )


@app.post("/start")
def start_session(
    request: Request,
    user_context: str = Form(""),
    difficulty: str = Form("medium"),
    scenario_id: str = Form(...),
    files: list[UploadFile] = File(None),
):
    scenarios = load_all_scenarios()
    scenario = scenarios.get(scenario_id)
    if not scenario:
        return RedirectResponse("/", status_code=303)

    # Process uploaded documents
    document_text = None
    if files and files[0].filename:
        file_data = []
        for f in files:
            content = f.file.read()
            if content:
                file_data.append((content, f.filename))
        if file_data:
            document_text = load_all_documents(file_data)

    # Create conversation
    conv = ConversationManager(
        scenario=scenario.to_dict(),
        difficulty=difficulty,
        user_context=user_context,
        document_text=document_text,
    )

    # Build initial chat messages
    chat_messages = [
        {"role": "customer", "content": conv.opening_response},
    ]

    # Store session
    _set_session(
        request,
        {
            "scenario_id": scenario_id,
            "difficulty": difficulty,
            "user_context": user_context,
            "document_text": document_text,
            "conversation": conv,
            "chat_messages": chat_messages,
        },
    )

    return RedirectResponse("/simulation", status_code=303)


@app.get("/simulation", response_class=HTMLResponse)
async def simulation_page(request: Request):
    sess = _get_session(request)
    conv = sess.get("conversation")
    if not conv:
        return RedirectResponse("/", status_code=303)

    scenarios = load_all_scenarios()
    scenario = scenarios[sess["scenario_id"]]
    difficulty = sess["difficulty"]
    state = conv.current_state or {}

    trust_ctx = _trust_bar_context(state, difficulty)
    avatar_b64 = _get_persona_image_b64(sess["scenario_id"], difficulty)

    diff_opt = DIFFICULTY_OPTIONS[difficulty]

    return templates.TemplateResponse(
        request,
        "simulation.html",
        context={
            "customer_name": scenario.customer.name,
            "customer_role": scenario.customer.role,
            "company_name": scenario.customer.company.name,
            "customer_avatar_b64": avatar_b64,
            "difficulty": difficulty,
            "difficulty_label": diff_opt["label"],
            "difficulty_icon": diff_opt["icon"],
            "messages": sess["chat_messages"],
            "game_over": conv.is_game_over,
            "game_won": conv.current_trust >= 90 and not conv.is_game_over,
            "trust_level": conv.current_trust,
            **trust_ctx,
        },
    )


@app.post("/chat", response_class=HTMLResponse)
def chat(request: Request, message: str = Form(...)):
    sess = _get_session(request)
    conv = sess.get("conversation")
    if not conv or conv.is_game_over:
        return HTMLResponse("")

    # Record user message
    sess["chat_messages"].append({"role": "csa", "content": message})

    # Get AI response
    try:
        result = conv.send_message(message)
    except Exception as e:
        logging.exception("Chat error")
        return HTMLResponse(
            '<div class="chat-message customer-message">'
            '<div class="chat-bubble" style="color:#C43501;">'
            "⚠️ Something went wrong. Please try again.</div></div>",
            status_code=200,  # Return 200 so HTMX swaps it in
        )
    customer_text = result["response"]
    state = result.get("internal_state", {})

    # Record customer message
    sess["chat_messages"].append(
        {
            "role": "customer",
            "content": customer_text,
            "trust_delta": state.get("trust_delta", 0),
            "trust_reason": state.get("trust_reason", ""),
        }
    )

    # Build trust bar context
    difficulty = sess["difficulty"]
    trust_ctx = _trust_bar_context(conv.current_state or {}, difficulty)
    avatar_b64 = _get_persona_image_b64(sess["scenario_id"], difficulty)

    return templates.TemplateResponse(
        request,
        "partials/chat_response.html",
        context={
            "customer_message": customer_text,
            "customer_avatar_b64": avatar_b64,
            "trust_delta": state.get("trust_delta", 0),
            "trust_reason": state.get("trust_reason", ""),
            "game_over": conv.is_game_over,
            "game_won": conv.current_trust >= 90 and not conv.is_game_over,
            **trust_ctx,
        },
    )


@app.get("/assessment", response_class=HTMLResponse)
def assessment_page(request: Request):
    sess = _get_session(request)
    conv = sess.get("conversation")
    if not conv:
        return RedirectResponse("/", status_code=303)

    scenarios = load_all_scenarios()
    scenario = scenarios[sess["scenario_id"]]
    difficulty = sess["difficulty"]

    # Generate assessment if not cached
    if "assessment" not in sess:
        transcript = conv.get_transcript()
        assessment = generate_assessment(
            scenario=scenario.to_dict(),
            difficulty=difficulty,
            trust_history=conv.trust_history,
            transcript=transcript,
        )
        sess["assessment"] = assessment

    assessment = sess["assessment"]

    # Trust history for chart
    trust_history = conv.trust_history
    trust_history_json = json.dumps(
        [{"trust_level": s.get("trust_level", 50)} for s in trust_history]
    )

    return templates.TemplateResponse(
        request,
        "assessment.html",
        context={
            "customer_name": scenario.customer.name,
            "customer_role": scenario.customer.role,
            "company_name": scenario.customer.company.name,
            "assessment": assessment,
            "trust_history": trust_history,
            "trust_history_json": trust_history_json,
        },
    )


@app.get("/retry")
async def retry(request: Request):
    sess = _get_session(request)
    if not sess:
        return RedirectResponse("/", status_code=303)

    scenarios = load_all_scenarios()
    scenario = scenarios[sess["scenario_id"]]
    difficulty = sess["difficulty"]

    # Re-create conversation with same settings
    conv = ConversationManager(
        scenario=scenario.to_dict(),
        difficulty=difficulty,
        user_context=sess.get("user_context", ""),
        document_text=sess.get("document_text"),
    )

    sess["conversation"] = conv
    sess["chat_messages"] = [
        {"role": "customer", "content": conv.opening_response},
    ]
    sess.pop("assessment", None)

    return RedirectResponse("/simulation", status_code=303)


@app.get("/download-report", response_class=PlainTextResponse)
async def download_report(request: Request):
    sess = _get_session(request)
    conv = sess.get("conversation")
    assessment = sess.get("assessment")
    if not conv or not assessment:
        return RedirectResponse("/", status_code=303)

    scenarios = load_all_scenarios()
    scenario = scenarios[sess["scenario_id"]]

    lines = [
        f"# Session Assessment: {scenario.title}",
        f"**Customer:** {scenario.customer.name}, {scenario.customer.role} at {scenario.customer.company.name}",
        f"**Outcome:** {assessment.get('outcome', 'N/A')}",
        f"**Final Trust:** {assessment.get('final_trust', 'N/A')}/100",
        "",
        "## Summary",
        assessment.get("outcome_summary", ""),
        "",
        "## Conversation Transcript",
        "",
    ]

    for entry in conv.get_transcript():
        role = "**CUSTOMER**" if entry["role"] == "customer" else "**CSA**"
        trust_info = ""
        if entry.get("trust_level") is not None:
            trust_info = f" [Trust: {entry['trust_level']}]"
        lines.append(f"{role} (Turn {entry['turn']}){trust_info}:")
        lines.append(f"> {entry['content']}")
        lines.append("")

    lines.append("## What the Customer Was Really Thinking")
    lines.append(assessment.get("customer_was_thinking", ""))
    lines.append("")
    lines.append("## Strengths")
    for s in assessment.get("strengths", []):
        lines.append(f"- {s}")
    lines.append("")
    lines.append("## Areas to Improve")
    for a in assessment.get("improvement_areas", []):
        lines.append(f"- {a}")
    lines.append("")
    lines.append("## Coaching Tips")
    for t in assessment.get("coaching_tips", []):
        lines.append(f"- {t}")

    content = "\n".join(lines)
    return PlainTextResponse(
        content,
        media_type="text/markdown",
        headers={
            "Content-Disposition": f'attachment; filename="assessment_{sess["scenario_id"]}_{sess["difficulty"]}.md"'
        },
    )


# ---------------------------------------------------------------------------
# Run with: uvicorn app:app --reload
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)
