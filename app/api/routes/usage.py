import httpx
from fastapi import APIRouter, Depends, Security
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.auth import require_api_key
from app.core.config import settings
from app.infrastructure.database import get_db
from app.models.project_task import ProjectTask

router = APIRouter(
    prefix="/api/usage",
    tags=["usage"],
    dependencies=[Security(require_api_key)],
)

# Cost per 1M tokens (USD)
_PRICING = {
    "o4-mini":          {"input": 1.10,  "output": 4.40},
    "gpt-4o":           {"input": 2.50,  "output": 10.00},
    "claude-sonnet-4-5":{"input": 3.00,  "output": 15.00},
    "deepseek-coder":   {"input": 0.14,  "output": 0.28},
    "gemini-2.5-flash": {"input": 0.075, "output": 0.30},
}

_PROVIDER = {
    "o4-mini": "openai",
    "gpt-4o": "openai",
    "claude-sonnet-4-5": "anthropic",
    "deepseek-coder": "deepseek",
    "gemini-2.5-flash": "google",
}


def _cost(model: str, input_tokens: int, output_tokens: int) -> float:
    p = _PRICING.get(model)
    if not p:
        return 0.0
    return (input_tokens / 1_000_000) * p["input"] + (output_tokens / 1_000_000) * p["output"]


async def _deepseek_balance() -> dict | None:
    if not settings.deepseek_api_key:
        return None
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            r = await client.get(
                "https://api.deepseek.com/user/balance",
                headers={"Authorization": f"Bearer {settings.deepseek_api_key}"},
            )
            if r.status_code == 200:
                data = r.json()
                infos = data.get("balance_infos", [])
                return infos[0] if infos else None
    except Exception:
        pass
    return None


@router.get("")
async def get_usage(db: AsyncSession = Depends(get_db)):
    tasks = (await db.execute(
        select(ProjectTask).where(ProjectTask.output_data.isnot(None))
    )).scalars().all()

    # Aggregate token usage per model
    totals: dict[str, dict] = {}
    for task in tasks:
        raw_usage = (task.output_data or {}).get("usage")
        if not raw_usage:
            continue
        entries = raw_usage if isinstance(raw_usage, list) else [raw_usage]
        for u in entries:
            if not isinstance(u, dict):
                continue
            model = u.get("model", "unknown")
            if model not in totals:
                totals[model] = {"model": model, "input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0, "provider": _PROVIDER.get(model, "unknown")}
            totals[model]["input_tokens"] += u.get("input_tokens", 0) or 0
            totals[model]["output_tokens"] += u.get("output_tokens", 0) or 0

    models = list(totals.values())
    for m in models:
        m["cost_usd"] = round(_cost(m["model"], m["input_tokens"], m["output_tokens"]), 6)

    total_cost = round(sum(m["cost_usd"] for m in models), 6)

    deepseek_balance = await _deepseek_balance()

    return {
        "models": models,
        "total_cost_usd": total_cost,
        "deepseek_balance": deepseek_balance,
    }
