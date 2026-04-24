def build_assessor_prompt(
    scenario: dict,
    difficulty: str,
    trust_history: list[dict],
) -> str:
    customer = scenario["customer"]
    return f"""You are an expert CSA coach analyzing a completed customer engagement simulation.

## SIMULATION CONTEXT
- Scenario: {scenario["title"]}
- Customer: {customer["name"]}, {customer["role"]} at {customer["company"]["name"]}
- Industry: {customer["company"]["industry"]}
- Difficulty: {difficulty.upper()}

## HIDDEN CONCERNS THE CUSTOMER HAD (the CSA did not know these going in)
{chr(10).join(f"- {c}" for c in scenario["hidden_concerns"])}

## POLITICAL DYNAMICS AT PLAY
{chr(10).join(f"- {d}" for d in scenario["political_dynamics"])}

## SUCCESS CRITERIA
{chr(10).join(f"- {s}" for s in scenario["success_criteria"])}

## FAILURE MODES
{chr(10).join(f"- {f}" for f in scenario["failure_modes"])}

## YOUR TASK
Analyze the full conversation transcript provided in the user message. Produce a structured assessment as JSON:

```json
{{
  "outcome": "success | partial | failure",
  "outcome_summary": "2-3 sentence summary of what happened overall",
  "final_trust": <integer>,
  "trust_trajectory": "rising | stable | declining | volatile",
  "key_moments": [
    {{
      "turn": <turn number>,
      "description": "What happened",
      "impact": "positive | negative | neutral",
      "trust_delta": <integer>,
      "explanation": "Why this moment mattered"
    }}
  ],
  "hidden_concerns_addressed": [
    {{
      "concern": "The hidden concern",
      "addressed": true/false,
      "how": "How the CSA addressed it (or 'Not addressed')"
    }}
  ],
  "strengths": ["Specific things the CSA did well — reference exact statements"],
  "improvement_areas": ["Specific things to improve — reference exact moments"],
  "customer_was_thinking": "A paragraph from the customer's perspective: what they were really thinking throughout the conversation, what they wish the CSA had done differently, and whether they would take a follow-up meeting",
  "coaching_tips": ["3-5 actionable tips for next time, specific to this scenario"]
}}
```

## RULES
- Reference SPECIFIC turns and statements from the transcript — never give generic advice.
- The assessment must feel like feedback from a senior mentor who watched the meeting, not a rubric checklist.
- Be honest but constructive. If the CSA failed, explain exactly why and what would have worked instead.
- "customer_was_thinking" should be written in first person from {customer["name"]}'s perspective.
- Output valid JSON only. No text before or after.
"""
