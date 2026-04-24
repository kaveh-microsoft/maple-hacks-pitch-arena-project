import json

from config import AZURE_OPENAI_DEPLOYMENT, call_openai, get_openai_client
from prompts.assessor_system import build_assessor_prompt


def generate_assessment(
    scenario: dict,
    difficulty: str,
    trust_history: list[dict],
    transcript: list[dict],
) -> dict:
    """Generate a post-session assessment report.

    Returns parsed assessment dict with outcome, key_moments, strengths, etc.
    """
    client = get_openai_client()

    system_prompt = build_assessor_prompt(
        scenario=scenario,
        difficulty=difficulty,
        trust_history=trust_history,
    )

    # Format transcript for the user message
    transcript_text = "## FULL CONVERSATION TRANSCRIPT\n\n"
    for entry in transcript:
        role_label = "CUSTOMER" if entry["role"] == "customer" else "CSA"
        trust_info = ""
        if entry["role"] == "customer" and entry.get("trust_level") is not None:
            trust_info = (
                f" [Trust: {entry['trust_level']}, Mood: {entry.get('emotional_state', 'unknown')}]"
            )
        transcript_text += (
            f"**{role_label}** (Turn {entry['turn']}){trust_info}:\n{entry['content']}\n\n"
        )

    # Add trust trajectory summary
    transcript_text += "\n## TRUST TRAJECTORY\n"
    for i, state in enumerate(trust_history):
        delta_str = (
            f"+{state['trust_delta']}" if state["trust_delta"] >= 0 else str(state["trust_delta"])
        )
        transcript_text += (
            f"Turn {i}: Trust={state['trust_level']} ({delta_str}) "
            f"— {state.get('trust_reason', 'N/A')}\n"
        )

    response = call_openai(
        client,
        model=AZURE_OPENAI_DEPLOYMENT,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": transcript_text},
        ],
        temperature=0.6,
        max_tokens=2000,
        response_format={"type": "json_object"},
    )

    raw = response.choices[0].message.content
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {
            "outcome": "error",
            "outcome_summary": "Assessment generation failed. Raw output preserved.",
            "raw_output": raw,
        }
