import ast
import asyncio
import json
import re
import anthropic
from langgraph.graph import StateGraph, START, END
from typing import TypedDict

from app.core.config import settings


class ValidationState(TypedDict):
    objective: str
    systems: list[dict]
    file_plan: list[dict]
    files: list[dict]
    validation_passed: bool
    validation_report: dict
    systems_to_regenerate: list[str]
    fallback_warning: str | None


_client = anthropic.AsyncAnthropic(api_key=settings.claude_api_key)

_QUALITY_PROMPT = """\
You are a senior software architect reviewing generated project code.

Score each dimension from 1 to 10 and list specific issues found.

Respond with ONLY a JSON object (no markdown fences):
{
  "scores": {
    "architecture": <1-10>,
    "security": <1-10>,
    "completeness": <1-10>,
    "code_quality": <1-10>
  },
  "issues": ["issue 1", "issue 2"],
  "notes": ["positive observation 1"]
}

Scoring guide:
- architecture: separation of concerns, layering, dependency direction, modularity
- security: auth, input validation, no hardcoded secrets, parameterized queries
- completeness: all planned files present, no unimplemented stubs, error handling exists
- code_quality: naming, structure, no dead code, idiomatic patterns for the language

This is generated starter code — do NOT penalize TODOs or placeholder values (e.g. DATABASE_URL=change-me).
Only penalize genuine problems that would break or compromise the system.
"""


# ── Stage 1: Syntax ──────────────────────────────────────────────────────────

def _is_python_file(path: str) -> bool:
    return path.endswith(".py")


def _check_syntax(files: list[dict]) -> dict:
    issues = []
    for f in files:
        path, content = f["path"], f.get("content", "")
        if not content.strip():
            issues.append(f"{path}: empty file")
            continue
        if content.strip().startswith("```"):
            issues.append(f"{path}: contains markdown fence artifacts")
            continue
        if content.strip().startswith("# Error generating") or content.strip().startswith("# Error:"):
            issues.append(f"{path}: generation failed — contains error placeholder")
            continue
        if _is_python_file(path):
            try:
                ast.parse(content)
            except SyntaxError as e:
                issues.append(f"{path}: syntax error — {e}")
    return {"passed": len(issues) == 0, "issues": issues}


# ── Stage 2: Structure ────────────────────────────────────────────────────────

def _check_structure(files: list[dict], file_plan: list[dict]) -> dict:
    issues = []
    generated_paths = {f["path"] for f in files}
    planned_paths = {p["path"] for p in file_plan}

    missing = planned_paths - generated_paths
    for path in sorted(missing):
        issues.append(f"Planned file not generated: {path}")

    extra = generated_paths - planned_paths
    for path in sorted(extra):
        issues.append(f"Unplanned file generated: {path}")

    return {"passed": len(issues) == 0, "issues": issues}


# ── Stage 3: Security (deterministic) ────────────────────────────────────────

_SECRET_PATTERNS = [
    (r'(?i)(password|secret|api_key|apikey|token|private_key)\s*=\s*["\'][^"\']{6,}["\']', "hardcoded secret"),
    (r'(?i)-----BEGIN (RSA |EC )?PRIVATE KEY-----', "embedded private key"),
]

_INJECTION_PATTERNS = [
    (r'f["\'].*SELECT.*\{', "potential SQL injection via f-string"),
    (r'f["\'].*DROP.*\{', "potential SQL injection via f-string"),
    (r'f["\'].*INSERT.*\{', "potential SQL injection via f-string"),
]

_DANGEROUS_CALLS = [
    (r'\bos\.system\s*\(', "os.system() — prefer subprocess with args list"),
    (r'\beval\s*\(', "eval() — dynamic code execution risk"),
    (r'\bexec\s*\(', "exec() — dynamic code execution risk"),
    (r'\bpickle\.loads?\s*\(', "pickle deserialization — RCE risk"),
]

_SAFE_EXCEPTIONS = re.compile(
    r'(?i)(change.me|your.?secret|example|placeholder|changethis|env\.get|os\.environ|settings\.)',
    re.IGNORECASE,
)


def _check_security(files: list[dict]) -> dict:
    issues = []
    for f in files:
        path, content = f["path"], f.get("content", "")
        if not content or not _is_python_file(path):
            continue
        for pattern, label in _SECRET_PATTERNS:
            for match in re.finditer(pattern, content):
                line = match.group(0)
                if not _SAFE_EXCEPTIONS.search(line):
                    issues.append(f"{path}: {label} — `{line.strip()[:60]}`")
        for pattern, label in _INJECTION_PATTERNS:
            if re.search(pattern, content):
                issues.append(f"{path}: {label}")
        for pattern, label in _DANGEROUS_CALLS:
            if re.search(pattern, content):
                issues.append(f"{path}: {label}")
    return {"passed": len(issues) == 0, "issues": issues}


# ── Stage 4: LLM Quality Review ───────────────────────────────────────────────

def _build_review_prompt(objective: str, systems: list[dict], files: list[dict]) -> str:
    system_summary = "\n".join(
        f"  [{s['name']}] {s['description']}: " + ", ".join(f['path'] for f in s.get('files', []))
        for s in systems
    )
    file_blocks = []
    for f in files:
        content = f.get("content", "").strip()
        preview = content[:800] + "\n... [truncated]" if len(content) > 800 else content
        file_blocks.append(f"### {f['path']}\n{preview}")
    code_section = "\n\n".join(file_blocks)
    return (
        f"Objective: {objective}\n\n"
        f"Systems:\n{system_summary}\n\n"
        f"Generated code (previews):\n\n{code_section}"
    )


async def _llm_quality_review(objective: str, systems: list[dict], files: list[dict]) -> dict:
    prompt = _build_review_prompt(objective, systems, files)
    try:
        message = await _client.messages.create(
            model="claude-sonnet-4-5",
            max_tokens=2048,
            system=_QUALITY_PROMPT,
            messages=[{"role": "user", "content": prompt}],
        )
        raw = message.content[0].text.strip()
        if raw.startswith("```"):
            lines = raw.splitlines()
            raw = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
        review = json.loads(raw)
        scores = review.get("scores", {})
        overall = round(sum(scores.values()) / len(scores), 1) if scores else 0.0
        return {
            "passed": True,
            "scores": scores,
            "overall": overall,
            "issues": review.get("issues", []),
            "notes": review.get("notes", []),
            "error": None,
            "usage": {"model": "claude-sonnet-4-5", "input_tokens": message.usage.input_tokens, "output_tokens": message.usage.output_tokens},
        }
    except Exception as e:
        return {
            "passed": True,
            "scores": {},
            "overall": None,
            "issues": [],
            "notes": [],
            "error": str(e),
            "usage": None,
        }


_QUALITY_THRESHOLD = 7.0


def _file_to_system(file_path: str, systems: list[dict]) -> str | None:
    for system in systems:
        for f in system.get("files", []):
            if f["path"] == file_path:
                return system["name"]
    return None


def _extract_systems_from_issues(issues: list[str], systems: list[dict]) -> set[str]:
    system_names = set()
    for issue in issues:
        path = issue.split(":")[0].strip()
        if "/" in path or "." in path:
            name = _file_to_system(path, systems)
            if name:
                system_names.add(name)
    return system_names


# ── Validation Node ───────────────────────────────────────────────────────────

async def validate_node(state: ValidationState) -> dict:
    files = state.get("files") or []
    file_plan = state.get("file_plan") or []
    systems = state.get("systems") or []
    objective = state.get("objective", "")

    print("  [Stages 1-3] Syntax, structure & security (parallel)...")
    syntax, structure, security = await asyncio.gather(
        asyncio.to_thread(_check_syntax, files),
        asyncio.to_thread(_check_structure, files, file_plan),
        asyncio.to_thread(_check_security, files),
    )

    print("  [Stage 4] LLM quality review (Claude Sonnet)...")
    quality = await _llm_quality_review(objective, systems, files)

    hard_passed = syntax["passed"]

    # ── Map issues to systems ─────────────────────────────────────────────────
    to_regen: set[str] = set()
    to_regen.update(_extract_systems_from_issues(syntax["issues"], systems))
    to_regen.update(_extract_systems_from_issues(security["issues"], systems))

    overall = quality.get("overall")
    if overall is not None and overall < _QUALITY_THRESHOLD:
        # Quality failures → regenerate "claude" systems (highest impact)
        to_regen.update(s["name"] for s in systems if s.get("llm") == "claude")

    report = {
        "stages": {
            "syntax": syntax,
            "structure": structure,
            "security": security,
            "quality": quality,
        },
        "passed": hard_passed,
        "usage": quality.get("usage"),
    }

    return {
        "validation_passed": hard_passed,
        "validation_report": report,
        "systems_to_regenerate": sorted(to_regen),
        "fallback_warning": f"LLM quality review unavailable: {quality['error']}" if quality.get("error") else None,
    }


def _build() -> StateGraph:
    graph = StateGraph(ValidationState)
    graph.add_node("validate", validate_node)
    graph.add_edge(START, "validate")
    graph.add_edge("validate", END)
    return graph


validation_graph = _build().compile()
