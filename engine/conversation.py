import json
import re

from config import AZURE_OPENAI_DEPLOYMENT, call_openai, get_openai_client
from prompts.customer_system import (
    DIFFICULTY_PROFILES,
    build_customer_system_prompt,
    get_opening_message,
)


class ConversationManager:
    def __init__(
        self,
        scenario: dict,
        difficulty: str,
        user_context: str,
        document_text: str | None = None,
    ):
        self.scenario = scenario
        self.difficulty = difficulty
        self.user_context = user_context
        self.document_text = document_text
        self.client = get_openai_client()

        # Build system prompt
        self.system_prompt = build_customer_system_prompt(
            scenario=scenario,
            difficulty=difficulty,
            user_context=user_context,
            document_text=document_text,
        )

        # Conversation history (OpenAI message format)
        self.messages: list[dict] = [{"role": "system", "content": self.system_prompt}]

        # Trust state history for assessment
        self.trust_history: list[dict] = []
        self.turn_count = 0
        self.is_game_over = False

        # Use GPT-generated opening when user provides context; static otherwise
        if user_context or document_text:
            opening = self._generate_context_aware_opening()
        else:
            opening = get_opening_message(scenario, difficulty)
        self._record_assistant_turn(opening)

    @property
    def current_trust(self) -> int:
        if self.trust_history:
            return self.trust_history[-1].get("trust_level", 50)
        return 50

    @property
    def current_state(self) -> dict | None:
        return self.trust_history[-1] if self.trust_history else None

    @property
    def opening_response(self) -> str:
        if self.trust_history:
            return self.trust_history[0].get("_response", "")
        return ""

    def _record_assistant_turn(self, parsed: dict):
        """Record a parsed assistant response into history."""
        state = parsed["internal_state"]
        state["_response"] = parsed["response"]
        state["_turn"] = self.turn_count
        self.trust_history.append(state)

        # Add to message history as raw response text (not JSON) for natural flow
        self.messages.append(
            {
                "role": "assistant",
                "content": parsed["response"],
            }
        )

        if state.get("is_game_over", False):
            self.is_game_over = True

    def _generate_context_aware_opening(self) -> dict:
        """Generate a context-aware opening message via GPT instead of static template."""
        diff = DIFFICULTY_PROFILES[self.difficulty]
        trigger = (
            "You are starting this meeting now. The CSA has not spoken yet. "
            "Deliver your opening statement. Reference the CSA's meeting context "
            "and any documents they shared — acknowledge what you've reviewed "
            "and set the agenda for the specific situation. Stay in character."
        )
        self.messages.append({"role": "user", "content": trigger})

        response = call_openai(
            self.client,
            model=AZURE_OPENAI_DEPLOYMENT,
            messages=self.messages,
            temperature=0.8,
            max_tokens=1000,
            response_format={"type": "json_object"},
        )

        raw = response.choices[0].message.content
        parsed = self._parse_response(raw)

        # Remove the trigger message (meta-prompt, not part of conversation)
        self.messages.pop()

        # Ensure valid internal_state with correct starting trust
        if "internal_state" not in parsed:
            parsed["internal_state"] = {
                "trust_level": diff["starting_trust"],
                "trust_delta": 0,
                "trust_reason": "Initial meeting — no trust change yet.",
                "detected_issues": [],
                "commitments_tracked": [],
                "contradictions": [],
                "emotional_state": "neutral",
                "is_game_over": False,
            }
        else:
            parsed["internal_state"]["trust_level"] = diff["starting_trust"]
            parsed["internal_state"]["trust_delta"] = 0

        return parsed

    def _parse_response(self, raw: str) -> dict:
        """Parse the JSON envelope from the model response, with fallback."""
        # Try direct JSON parse
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            pass

        # Try extracting JSON from markdown code block
        json_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw, re.DOTALL)
        if json_match:
            try:
                return json.loads(json_match.group(1))
            except json.JSONDecodeError:
                pass

        # Try finding any JSON object in the text
        brace_match = re.search(r"\{.*\}", raw, re.DOTALL)
        if brace_match:
            try:
                return json.loads(brace_match.group(0))
            except json.JSONDecodeError:
                pass

        # Fallback: return raw text as response with neutral state
        return {
            "response": raw,
            "internal_state": {
                "trust_level": self.current_trust,
                "trust_delta": 0,
                "trust_reason": "Response format error — trust unchanged",
                "detected_issues": [],
                "commitments_tracked": (
                    self.current_state.get("commitments_tracked", [])
                    if self.current_state
                    else []
                ),
                "contradictions": [],
                "emotional_state": (
                    self.current_state.get("emotional_state", "neutral")
                    if self.current_state
                    else "neutral"
                ),
                "is_game_over": False,
            },
        }

    def send_message(self, user_input: str) -> dict:
        """Send a CSA message and get the customer response.

        Returns the parsed JSON envelope with 'response' and 'internal_state'.
        """
        if self.is_game_over:
            return {
                "response": "(The customer has ended the meeting.)",
                "internal_state": self.trust_history[-1] if self.trust_history else {},
            }

        self.turn_count += 1
        self.messages.append({"role": "user", "content": user_input})

        response = call_openai(
            self.client,
            model=AZURE_OPENAI_DEPLOYMENT,
            messages=self.messages,
            temperature=0.8,
            max_tokens=2000,
            response_format={"type": "json_object"},
        )

        raw_content = response.choices[0].message.content
        parsed = self._parse_response(raw_content)

        # Ensure internal_state exists
        if "internal_state" not in parsed:
            parsed["internal_state"] = {
                "trust_level": self.current_trust,
                "trust_delta": 0,
                "trust_reason": "Parse error",
                "detected_issues": [],
                "commitments_tracked": [],
                "contradictions": [],
                "emotional_state": "neutral",
                "is_game_over": False,
            }

        self._record_assistant_turn(parsed)
        return parsed

    def get_transcript(self) -> list[dict]:
        """Return the conversation as a readable transcript for assessment."""
        transcript = []
        turn = 0
        for msg in self.messages:
            if msg["role"] == "system":
                continue
            if msg["role"] == "assistant":
                state = (
                    self.trust_history[turn] if turn < len(self.trust_history) else {}
                )
                transcript.append(
                    {
                        "role": "customer",
                        "content": msg["content"],
                        "turn": turn,
                        "trust_level": state.get("trust_level"),
                        "emotional_state": state.get("emotional_state"),
                    }
                )
                turn += 1
            elif msg["role"] == "user":
                transcript.append(
                    {
                        "role": "csa",
                        "content": msg["content"],
                        "turn": turn,
                    }
                )
        return transcript
