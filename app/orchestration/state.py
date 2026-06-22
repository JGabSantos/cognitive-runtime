from typing import TypedDict


class ArchitectState(TypedDict):
    objective: str
    project_id: str
    mode: str
    existing_files: list[dict]
    plan: list[str]
    systems: list[dict]
    file_plan: list[dict]
    project_slug: str | None
    fallback_warning: str | None
    usage: dict | None


class ResearchState(TypedDict):
    objective: str
    findings: list[str]
    fallback_warning: str | None
    usage: dict | None


class CodingState(TypedDict):
    objective: str
    project_id: str
    mode: str
    existing_files: list[dict]
    context_files: list[dict]  # code from other already-generated systems (cross-system interface context)
    plan: list[str]
    systems: list[dict]
    file_plan: list[dict]
    findings: list[str]
    files: list[dict]
    systems_to_regenerate: list[str]
    code_output: str | None
    validation_report: dict
    fallback_warning: str | None
    usage: dict | None


class CognitiveState(TypedDict):
    task_id: str
    project_id: str
    objective: str
    mode: str
    existing_files: list[dict]
    project_slug: str
    plan: list[str]
    systems: list[dict]
    file_plan: list[dict]
    findings: list[str]
    files: list[dict]
    systems_to_regenerate: list[str]
    code_output: str | None
    validation_passed: bool | None
    validation_report: dict
    refinement_attempts: int
    result: str | None
    error: str | None
    warnings: list[str]
