import json
import re

from openai import AsyncOpenAI
from langgraph.graph import StateGraph, START, END

from app.core.config import settings
from app.orchestration.state import ArchitectState


_client = AsyncOpenAI(api_key=settings.openai_api_key)

_CREATE_PROMPT = """\
You are an expert software architect. Design the project structure organized into logical systems.

Each system is assigned to a specific LLM for code generation:
- "claude": core business logic, API layer, database models, complex algorithms, security-critical code
- "deepseek": infrastructure (Docker, dependencies), frontend/templates (HTML/CSS/JS), config, utilities

Respond with ONLY a JSON object — no prose, no markdown fences:
{
  "name": "short-project-name",
  "plan": ["high-level step 1", "step 2", ...],
  "systems": [
    {
      "name": "api",
      "llm": "claude",
      "description": "Core API with routes, models and business logic",
      "files": [
        {"path": "src/main.py", "description": "FastAPI application entry point"},
        {"path": "src/models.py", "description": "SQLAlchemy ORM models with relationships"}
      ]
    },
    {
      "name": "infrastructure",
      "llm": "deepseek",
      "description": "Docker, dependencies, environment configuration",
      "files": [
        {"path": "requirements.txt", "description": "Python dependencies pinned to specific versions"},
        {"path": "Dockerfile", "description": "Single-stage Docker image"},
        {"path": "docker-compose.yml", "description": "Service orchestration with healthchecks"},
        {"path": ".env.example", "description": "Environment variables template"},
        {"path": "README.md", "description": "Quick-start documentation"}
      ]
    }
  ]
}

The "name" field: 2-4 words in kebab-case describing the project (e.g. "dollar-monitor", "task-api", "crypto-dashboard"). Short and descriptive — this becomes the project directory name.

System design rules:
- Create 2-4 systems based on project complexity. Typical: api + infrastructure. Add frontend or worker if needed.
- Files in the same system must be tightly coupled and internally consistent (generated together by one LLM).
- Each file belongs to exactly one system.
- "infrastructure" system (deepseek) ALWAYS includes: requirements.txt, Dockerfile, docker-compose.yml, .env.example, README.md.
- Every non-infrastructure system MUST include a test file as its LAST entry:
  {"path": "tests/test_{system_name}.py", "description": "Automated pytest tests covering all main use cases, edge cases, and error paths for this system"}
  Example: system "api" → tests/test_api.py, system "worker" → tests/test_worker.py.

Critical rules for infrastructure files:
- requirements.txt MUST be at project root (path: "requirements.txt"), never inside src/.
- Dockerfile: COPY commands must reference files that exist in your file list.
- docker-compose.yml host ports — use ONLY the mappings below (never invent other ports; never use ports above 10000 or below 1024):
    Web/API (FastAPI, Flask, Django, Express, etc.): 8080:8000
    Node.js frontend (React, Vue, etc.):             3000:3000
    PostgreSQL:                                       5432:5432
    MySQL / MariaDB:                                  3306:3306
    Redis:                                            6379:6379
    MongoDB:                                          27017:27017
    RabbitMQ AMQP / management:                       5672:5672 and 15672:15672
    Elasticsearch:                                    9200:9200
    Kafka:                                            9092:9092
    MinIO API / console:                              9000:9000 and 9001:9001
    Nginx (reverse proxy):                            8080:80
    Grafana:                                          3001:3000
    Prometheus:                                       9090:9090
    Any other service: use the service's standard/official port on both sides (host==container).
- Use named volumes for database persistence.
"""

_MODIFY_PROMPT = """\
You are an expert software architect reviewing an existing project to plan modifications.

You will receive:
1. The existing project structure (systems and files currently on disk)
2. The modification request

Your job: decide which files need to be CREATED or MODIFIED to implement the request.
Return ONLY the files that need changes — do NOT include files that stay unchanged.

Respond with ONLY a JSON object — no prose, no markdown fences:
{
  "name": "existing-project-name",
  "plan": ["step 1", "step 2", ...],
  "systems": [
    {
      "name": "api",
      "llm": "claude",
      "description": "What changes in this system",
      "files": [
        {"path": "src/auth.py", "description": "NEW: JWT authentication module"},
        {"path": "src/main.py", "description": "MODIFY: add auth middleware and protected routes"}
      ]
    }
  ]
}

Rules:
- Only include systems that have at least one file to create or modify.
- Mark each file description with "NEW:" or "MODIFY:" so the coder knows the intent.
- Use the same file paths as in the existing project (exact match for MODIFY).
- If infrastructure changes are needed (e.g., new dependency), include them in an "infrastructure" system.
- LLM assignment: "claude" for business logic/API, "deepseek" for infrastructure/frontend.
- If you modify logic in a system, always include its test file (tests/test_{system_name}.py) marked "MODIFY:" or "NEW:" to keep tests in sync with the new behavior.

Coupling and impact analysis — think through the full chain of changes before listing files:
- API contract changes (routes, request/response schemas, event formats): also include every consumer of that API.
- Database model changes: include both the model layer AND all query sites that touch the changed model.
- New pip/npm dependency: include the infrastructure system to update requirements.txt and docker-compose.yml.
- File rename or move: include all files that import from the old path.
- A single feature typically touches: (1) data model, (2) business logic, (3) API route, (4) infrastructure if new dep, (5) frontend if UI changes.

Do NOT underestimate scope. Missing a coupled file causes the coder to produce inconsistent code across systems.
"""


def _existing_project_context(existing_files: list[dict]) -> str:
    """Summarize existing project files for the Architect prompt."""
    if not existing_files:
        return ""
    lines = ["Existing project files currently on disk:"]
    for f in existing_files:
        content = f.get("content", "")
        preview = content[:200].replace("\n", " ").strip()
        lines.append(f"  - {f['path']}: {preview[:100]}{'...' if len(preview) > 100 else ''}")
    return "\n".join(lines)


async def plan_node(state: ArchitectState) -> dict:
    mode = state.get("mode", "create")
    existing_files = state.get("existing_files") or []

    if mode == "modify":
        system_prompt = _MODIFY_PROMPT
        context = _existing_project_context(existing_files)
        user_message = f"{context}\n\nModification request: {state['objective']}"
    else:
        system_prompt = _CREATE_PROMPT
        user_message = state["objective"]

    last_error = None
    for model in ("o4-mini", "gpt-4o"):
        try:
            response = await _client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message},
                ],
                temperature=1,
                max_completion_tokens=2048,
            )
            raw = response.choices[0].message.content.strip()
            if raw.startswith("```"):
                lines = raw.splitlines()
                raw = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
            data = json.loads(raw)
            plan = data.get("plan", [])
            systems = data.get("systems", [])
            project_name = data.get("name", "").strip().lower()
            # Sanitize: keep only alphanumeric and hyphens, max 40 chars
            project_name = re.sub(r"[^a-z0-9-]", "-", project_name)
            project_name = re.sub(r"-+", "-", project_name).strip("-")[:40]
            if isinstance(plan, list) and isinstance(systems, list) and systems:
                file_plan = [
                    {**f, "system": s["name"], "llm": s["llm"]}
                    for s in systems
                    for f in s.get("files", [])
                ]
                u = response.usage
                return {
                    "plan": plan,
                    "systems": systems,
                    "file_plan": file_plan,
                    "project_slug": project_name or None,
                    "fallback_warning": None,
                    "usage": {"model": model, "input_tokens": u.prompt_tokens, "output_tokens": u.completion_tokens},
                }
        except Exception as e:
            last_error = str(e)
            continue

    fallback_systems = [{
        "name": "api",
        "llm": "claude",
        "description": "Main implementation",
        "files": [{"path": "main.py", "description": "Main implementation"}],
    }]
    return {
        "plan": [f"Implement: {state['objective']}"],
        "systems": fallback_systems,
        "file_plan": [{"path": "main.py", "description": "Main implementation", "system": "api", "llm": "claude"}],
        "fallback_warning": f"Architect (OpenAI) fallback: {last_error}",
        "usage": None,
    }


def _build() -> StateGraph:
    graph = StateGraph(ArchitectState)
    graph.add_node("plan", plan_node)
    graph.add_edge(START, "plan")
    graph.add_edge("plan", END)
    return graph


architect_graph = _build().compile()
