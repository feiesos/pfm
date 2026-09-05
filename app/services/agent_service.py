import json
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import timedelta

from django.conf import settings
from django.db.models import Sum
from django.utils import timezone
from langchain.agents import create_agent
from langchain.tools import ToolRuntime, tool
from langchain_openai import ChatOpenAI

from ..models import Account, Budget, FinancialGoal, Transaction


class AgentServiceError(Exception):
    pass


@dataclass(frozen=True)
class AgentContext:
    user_id: int


SYSTEM_PROMPT = """你是 PFM 的个人财务分析 Agent。
你只能基于工具返回的当前用户数据回答，不要编造余额、交易或预算数据。
涉及账户、收支、预算或目标的问题，必须先调用相应工具。
所有工具都是只读的，你不能创建、修改或删除任何财务数据。
回答使用简洁的中文，金额保留两位小数；明确区分事实数据和一般性建议。
不要索要、输出或推断用户的密码、API 密钥或其他身份凭证。
"""


def _user_id(runtime: ToolRuntime) -> int:
    user_id = getattr(runtime.context, "user_id", None)
    if not user_id:
        raise ValueError("Missing authenticated user context")
    return user_id


def _money(value):
    return float(value or 0)


@tool
def account_summary(runtime: ToolRuntime) -> str:
    """查询当前用户的启用账户和总余额。"""
    user_id = _user_id(runtime)
    accounts = list(
        Account.objects.filter(user_id=user_id, is_active=True).values(
            "name", "account_type", "balance", "currency"
        )
    )
    total = sum(_money(account["balance"]) for account in accounts)
    return json.dumps(
        {"total_balance": total, "accounts": accounts},
        ensure_ascii=False,
        default=_money,
    )


@tool
def spending_summary(runtime: ToolRuntime, days: int = 30) -> str:
    """查询当前用户最近一段时间的收入、支出和分类支出。days 必须在 1 到 365 之间。"""
    user_id = _user_id(runtime)
    days = max(1, min(days, 365))
    end_date = timezone.now().date()
    start_date = end_date - timedelta(days=days - 1)
    transactions = Transaction.objects.filter(
        user_id=user_id, date__range=[start_date, end_date]
    )
    totals = transactions.values("transaction_type").annotate(total=Sum("amount"))
    by_type = {item["transaction_type"]: _money(item["total"]) for item in totals}
    categories = (
        transactions.filter(transaction_type="EXPENSE", category__isnull=False)
        .values("category__name")
        .annotate(total=Sum("amount"))
        .order_by("-total")[:10]
    )
    return json.dumps(
        {
            "start_date": str(start_date),
            "end_date": str(end_date),
            "income": by_type.get("INCOME", 0),
            "expense": by_type.get("EXPENSE", 0),
            "net": by_type.get("INCOME", 0) - by_type.get("EXPENSE", 0),
            "expense_by_category": list(categories),
        },
        ensure_ascii=False,
        default=_money,
    )


@tool
def budget_status(runtime: ToolRuntime) -> str:
    """查询当前用户正在生效的预算、已用金额和剩余金额。"""
    user_id = _user_id(runtime)
    today = timezone.now().date()
    budgets = Budget.objects.filter(
        user_id=user_id, start_date__lte=today, end_date__gte=today
    ).select_related("category")
    result = []
    for budget in budgets:
        result.append(
            {
                "category": budget.category.name,
                "amount": _money(budget.amount),
                "spent": _money(budget.spent),
                "remaining": _money(budget.remaining),
                "percentage": _money(budget.percentage),
            }
        )
    return json.dumps(result, ensure_ascii=False)


@tool
def goal_status(runtime: ToolRuntime) -> str:
    """查询当前用户进行中的财务目标和完成进度。"""
    user_id = _user_id(runtime)
    goals = FinancialGoal.objects.filter(
        user_id=user_id, status="IN_PROGRESS"
    ).order_by("target_date")
    return json.dumps(
        [
            {
                "name": goal.name,
                "target_amount": _money(goal.target_amount),
                "current_amount": _money(goal.current_amount),
                "progress_percentage": goal.progress_percentage,
                "target_date": str(goal.target_date),
            }
            for goal in goals
        ],
        ensure_ascii=False,
    )


def available_models() -> tuple[str, ...]:
    return tuple(settings.AI_MODELS)


def _build_agent(model_name: str | None = None):
    selected_model = model_name or settings.AI_MODEL
    if not settings.AI_API_KEY or not selected_model:
        raise AgentServiceError("AI_API_KEY and AI_MODEL must be configured")
    if selected_model not in available_models():
        raise AgentServiceError("Selected AI model is not allowed")

    model = ChatOpenAI(
        model=selected_model,
        api_key=settings.AI_API_KEY,
        base_url=settings.AI_BASE_URL.rstrip("/") or None,
        streaming=True,
        temperature=0.2,
        max_retries=2,
        timeout=30,
    )
    return create_agent(
        model=model,
        tools=[account_summary, spending_summary, budget_status, goal_status],
        system_prompt=SYSTEM_PROMPT,
        context_schema=AgentContext,
        name="pfm_finance_agent",
    )


def _message_text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(
            block.get("text", "") for block in content if isinstance(block, dict)
        )
    return str(content)


def _chunk_text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(
            block.get("text", "")
            for block in content
            if isinstance(block, dict) and block.get("type") in (None, "text")
        )
    return ""


async def stream_agent(
    *, user_id: int, message: str, history: list[str], model_name: str | None = None
) -> AsyncIterator[dict]:
    """Stream agent tokens and finish with the updated session history."""
    try:
        agent = _build_agent(model_name=model_name)
        messages = [
            {
                "role": "user" if index % 2 == 0 else "assistant",
                "content": content,
            }
            for index, content in enumerate(history)
        ]
        messages.append({"role": "user", "content": message})
        response_parts = []
        tools_used = []

        async for chunk in agent.astream(
            {"messages": messages},
            context=AgentContext(user_id=user_id),
            stream_mode="messages",
            version="v1",
        ):
            if not isinstance(chunk, tuple) or len(chunk) != 2:
                continue
            message_chunk, _metadata = chunk
            chunk_type = getattr(message_chunk, "type", "")
            tool_name = getattr(message_chunk, "name", None)
            if chunk_type == "tool" and tool_name and tool_name not in tools_used:
                tools_used.append(tool_name)
                yield {"tools": [tool_name]}
                continue
            text = _chunk_text(getattr(message_chunk, "content", ""))
            if text:
                response_parts.append(text)
                yield {"token": text}

        response = "".join(response_parts)
        yield {
            "done": True,
            "tools_used": tools_used,
            "history": [*history, message, response][-20:],
        }
    except AgentServiceError as exc:
        yield {"error": str(exc)}
    except Exception:
        yield {"error": "Finance agent request failed"}


def run_agent(
    *, user_id: int, message: str, history: list[str], model_name: str | None = None
) -> tuple[str, list[str], list[str]]:
    try:
        agent = _build_agent(model_name=model_name)
        messages = []
        for index, content in enumerate(history):
            messages.append(
                {
                    "role": "user" if index % 2 == 0 else "assistant",
                    "content": content,
                }
            )
        messages.append({"role": "user", "content": message})
        result = agent.invoke(
            {"messages": messages},
            context=AgentContext(user_id=user_id),
        )
        response = _message_text(result["messages"][-1].content)
        tools_used = [
            item.name
            for item in result["messages"]
            if getattr(item, "type", None) == "tool" and getattr(item, "name", None)
        ]
        return response, [*history, message, response][-20:], list(dict.fromkeys(tools_used))
    except AgentServiceError:
        raise
    except Exception as exc:
        raise AgentServiceError("Finance agent request failed") from exc
