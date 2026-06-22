import json

from google import genai
from langgraph.graph import StateGraph, START, END

from app.core.config import settings
from app.orchestration.state import ResearchState


_client = genai.Client(api_key=settings.gemini_api_key)

_SYSTEM_PROMPT = """\
You are a technical research assistant. Given a software project objective, gather concrete, \
actionable findings that will help an engineering team implement it correctly.

Focus your research across these areas:
1. Technology choices: specific libraries/frameworks with versions, and why they fit this use case
2. Architecture patterns: proven patterns for this type of system (e.g. event-driven, CQRS, saga)
3. Common pitfalls: known gotchas, anti-patterns, and failure modes in this domain
4. Integration points: how the key components connect (auth flow, DB access patterns, async queues)
5. Security considerations: relevant threats, mitigations, and secure-by-default practices

Return 6-10 findings. Each finding must be specific and actionable — cite concrete names, versions, \
or patterns. Avoid generic advice like "handle errors" or "use a database".

Respond with a JSON array of strings — each string is one concise finding.
No prose, no markdown, just the JSON array.

Good examples:
["Use SQLAlchemy 2.0 async sessions with NullPool in Celery workers to avoid event-loop conflicts", \
"FastAPI Depends() injection makes auth middleware testable — avoid global state", \
"Redis pub/sub drops messages if no subscriber is active — use Redis Streams for guaranteed delivery", \
"JWT HS256 is fine for single-service; use RS256 if multiple services need to verify tokens independently"]

Bad examples (too generic — do NOT produce these):
["Use a database", "Implement authentication", "Handle errors properly"]
"""


async def retrieve_node(state: ResearchState) -> dict:
    last_error = None
    try:
        response = await _client.aio.models.generate_content(
            model="gemini-2.5-flash",
            contents=f"{_SYSTEM_PROMPT}\n\nObjective: {state['objective']}",
        )
        raw = response.text.strip()
        if raw.startswith("```"):
            lines = raw.splitlines()
            raw = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
        findings = json.loads(raw)
        if isinstance(findings, list) and all(isinstance(s, str) for s in findings):
            meta = getattr(response, "usage_metadata", None)
            usage = {
                "model": "gemini-2.5-flash",
                "input_tokens": getattr(meta, "prompt_token_count", 0) or 0,
                "output_tokens": getattr(meta, "candidates_token_count", 0) or 0,
            } if meta else None
            return {"findings": findings, "fallback_warning": None, "usage": usage}
    except Exception as e:
        last_error = str(e)

    return {
        "findings": [f"Research context for: {state['objective']}"],
        "fallback_warning": f"Research (Gemini) fallback: {last_error}",
        "usage": None,
    }


def _build() -> StateGraph:
    graph = StateGraph(ResearchState)
    graph.add_node("retrieve", retrieve_node)
    graph.add_edge(START, "retrieve")
    graph.add_edge("retrieve", END)
    return graph


research_graph = _build().compile()
