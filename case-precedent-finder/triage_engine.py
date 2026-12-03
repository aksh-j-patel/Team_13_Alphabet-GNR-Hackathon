import json
import os
from typing import List, Literal, Optional
from google import genai
from google.genai import types
from pydantic import BaseModel, Field
from knowledge_base import KNOWLEDGE_REPOSITORIES


# --- Structured Output Schemas ---

class ExtractedSignals(BaseModel):
    component: str = Field(description="Affected product component, e.g., Gateway, Auth-Service, Unknown")
    version: str = Field(description="Product version mentioned, e.g., v4.2, or 'Unspecified'")
    symptoms: List[str] = Field(description="Key technical symptoms and error indicators")
    environment_context: str = Field(description="Recent changes, resource state (CPU/RAM), or deployment details")


class PrecedentMatch(BaseModel):
    record_id: str = Field(description="Exact ID from the repository, e.g., CASE-9088, BUG-3312, PB-109")
    category: Literal["Active Current Case", "Known Bug", "Recommended Playbook", "Past Resolved Case"]
    title: str
    confidence_score: int = Field(ge=0, le=100, description="Relevance and compatibility score (0-100)")
    version_compatibility: Literal["Exact Match", "Compatible", "Version Mismatch / Outdated", "General"]
    verification_badge: str = Field(description="e.g., 'Live Peer Incident', 'Official Verified', 'Fix in Progress', 'Unverified / Speculative'")
    why_it_matched: str = Field(description="Concise explanation linking customer symptoms to this record")
    watch_outs: Optional[str] = Field(description="Warnings about version drift, unverified fixes, or status caveats")
    extracted_steps: List[str] = Field(description="Exact, strictly grounded troubleshooting steps or commands from the record")


class TriageBriefing(BaseModel):
    signals: ExtractedSignals
    is_novel_or_low_confidence: bool = Field(
        description="True if no high-confidence bug/case match exists for the customer's version/symptom"
    )
    executive_triage_summary: str = Field(
        description="2-3 sentence briefing answering: Have we solved this? Is someone else dealing with it now? Is there a bug/playbook?"
    )
    matches: List[PrecedentMatch] = Field(
        description="Ranked list of relevant precedents across all 4 sources, ordered by confidence_score descending"
    )
    recommended_action_plan: List[str] = Field(
        description="Ordered, grounded step-by-step action plan for the TSR. Never fabricate fixes if novel."
    )


# --- Gemini API Triage Orchestrator ---

SYSTEM_INSTRUCTION = """
You are the Case & Precedent Finder Assistant for Technical Support Representatives (TSRs).
Your job is to parse incoming customer problem statements, cross-reference them against four internal support repositories
(Active Cases, Known Bugs, Official Playbooks, Past Cases), and produce a strictly grounded Triage Briefing.

CRITICAL GUARDRAILS:
1. STRICT GROUNDING: Only cite record IDs, root causes, commands, and steps explicitly present in the provided knowledge repositories. Never invent bug IDs, CLI commands, or fixes.
2. SYMPTOM-TO-ROOT-CAUSE MAPPING: Bridge plain customer descriptions (e.g., 'stalls at 80% with normal CPU') to underlying engineering root causes (e.g., 'async batch worker connection pool exhaustion').
3. VERSION DRIFT PROTECTION: Explicitly compare the customer's product version against each record's version. Flag older-version fixes (e.g., v4.0 JVM flags applied to v4.2) as 'Version Mismatch / Outdated' and warn the TSR not to apply obsolete steps.
4. QUALITY WEIGHTING: Down-rank or warn against tickets marked 'Unverified / Closed - No Customer Response'.
5. NOVEL ISSUE FALLBACK: If no record matches the customer's issue/version with high confidence, set `is_novel_or_low_confidence = true` and recommend diagnostic data collection (e.g., PB-001) without fabricating a root cause.
"""


def run_triage_pipeline(
    ticket_id: str,
    severity: str,
    problem_statement: str,
    override_component: Optional[str] = None,
    override_version: Optional[str] = None,
    api_key: Optional[str] = None
) -> TriageBriefing:
    """Executes Signal Extraction, Multi-Source Retrieval/Ranking, and Grounded Synthesis via Gemini API."""
    key = api_key or os.environ.get("GEMINI_API_KEY")
    if not key:
        raise ValueError("GEMINI_API_KEY is missing. Provide it in the UI sidebar or environment variables.")

    client = genai.Client(api_key=key)

    user_prompt = f"""
NEW INCOMING SUPPORT TICKET:
- Ticket ID: {ticket_id}
- Severity: {severity}
- TSR Manual Signal Overrides: Component={override_component or 'Auto-detect'}, Version={override_version or 'Auto-detect'}
- Customer Problem Statement:
\"\"\"{problem_statement}\"\"\"

KNOWLEDGE REPOSITORIES (JSON):
{json.dumps(KNOWLEDGE_REPOSITORIES, indent=2)}

Analyze the ticket, extract diagnostic signals, retrieve and rank relevant records across all four repositories, and synthesize the TSR Triage Briefing.
"""

    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=user_prompt,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            response_mime_type="application/json",
            response_schema=TriageBriefing,
            temperature=0.1,
        ),
    )

    return TriageBriefing.model_validate_json(response.text)