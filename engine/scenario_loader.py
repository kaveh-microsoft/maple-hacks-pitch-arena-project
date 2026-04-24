from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml


@dataclass
class CustomerCompany:
    name: str
    industry: str
    size: str
    region: str
    context: str


@dataclass
class CustomerProfile:
    role: str
    name: str
    company: CustomerCompany


@dataclass
class Personality:
    communication_style: str
    decision_making: str
    trust_signals: str
    distrust_triggers: str
    quirks: str


@dataclass
class TrustBehaviors:
    champion: str
    engaged: str
    neutral: str
    skeptical: str
    hostile: str
    disengaged: str


@dataclass
class Scenario:
    id: str
    title: str
    subtitle: str
    customer: CustomerProfile
    personality: Personality
    hidden_concerns: list[str]
    political_dynamics: list[str]
    opening_statement: str
    key_topics: list[str]
    escalation_triggers: list[str]
    de_escalation_opportunities: list[str]
    success_criteria: list[str]
    failure_modes: list[str]
    trust_behaviors: TrustBehaviors
    difficulty_modifier: str = "medium"

    def to_dict(self) -> dict:
        """Convert back to a plain dict for prompt injection."""
        return {
            "id": self.id,
            "title": self.title,
            "subtitle": self.subtitle,
            "difficulty_modifier": self.difficulty_modifier,
            "customer": {
                "name": self.customer.name,
                "role": self.customer.role,
                "company": {
                    "name": self.customer.company.name,
                    "industry": self.customer.company.industry,
                    "size": self.customer.company.size,
                    "region": self.customer.company.region,
                    "context": self.customer.company.context,
                },
            },
            "personality": {
                "communication_style": self.personality.communication_style,
                "decision_making": self.personality.decision_making,
                "trust_signals": self.personality.trust_signals,
                "distrust_triggers": self.personality.distrust_triggers,
                "quirks": self.personality.quirks,
            },
            "hidden_concerns": self.hidden_concerns,
            "political_dynamics": self.political_dynamics,
            "opening_statement": self.opening_statement,
            "key_topics": self.key_topics,
            "escalation_triggers": self.escalation_triggers,
            "de_escalation_opportunities": self.de_escalation_opportunities,
            "success_criteria": self.success_criteria,
            "failure_modes": self.failure_modes,
            "trust_behaviors": {
                "champion": self.trust_behaviors.champion,
                "engaged": self.trust_behaviors.engaged,
                "neutral": self.trust_behaviors.neutral,
                "skeptical": self.trust_behaviors.skeptical,
                "hostile": self.trust_behaviors.hostile,
                "disengaged": self.trust_behaviors.disengaged,
            },
        }

    def summary_dict(self) -> dict:
        """Lightweight summary for scenario selector prompt."""
        return {
            "id": self.id,
            "title": self.title,
            "subtitle": self.subtitle,
            "difficulty_modifier": self.difficulty_modifier,
            "customer": {
                "role": self.customer.role,
                "company": {
                    "industry": self.customer.company.industry,
                },
            },
            "key_topics": self.key_topics,
        }


def _parse_scenario(data: dict) -> Scenario:
    company_data = data["customer"]["company"]
    company = CustomerCompany(
        name=company_data["name"],
        industry=company_data["industry"],
        size=company_data["size"],
        region=company_data["region"],
        context=company_data["context"],
    )
    customer = CustomerProfile(
        role=data["customer"]["role"],
        name=data["customer"]["name"],
        company=company,
    )
    personality = Personality(**data["personality"])
    trust_behaviors = TrustBehaviors(**data["trust_behaviors"])

    return Scenario(
        id=data["id"],
        title=data["title"],
        subtitle=data["subtitle"],
        difficulty_modifier=data.get("difficulty_modifier", "medium"),
        customer=customer,
        personality=personality,
        hidden_concerns=data["hidden_concerns"],
        political_dynamics=data["political_dynamics"],
        opening_statement=data["opening_statement"],
        key_topics=data["key_topics"],
        escalation_triggers=data["escalation_triggers"],
        de_escalation_opportunities=data["de_escalation_opportunities"],
        success_criteria=data["success_criteria"],
        failure_modes=data["failure_modes"],
        trust_behaviors=trust_behaviors,
    )


@lru_cache(maxsize=1)
def load_all_scenarios(scenarios_dir: str | None = None) -> dict[str, "Scenario"]:
    if scenarios_dir is None:
        scenarios_dir = str(Path(__file__).parent.parent / "scenarios")

    scenarios_path = Path(scenarios_dir)

    scenarios = {}
    for yaml_file in sorted(scenarios_path.glob("*.yaml")):
        with open(yaml_file, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
        scenario = _parse_scenario(data)
        scenarios[scenario.id] = scenario
    return scenarios
