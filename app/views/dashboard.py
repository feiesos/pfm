from calendar import monthrange

from django.contrib.auth.decorators import login_required
from django.db.models import Sum
from django.shortcuts import render
from django.utils import timezone

from ..models import Account, Budget, FinancialGoal, Transaction


@login_required
def dashboard(request):
    user = request.user
    today = timezone.now().date()
    month_start = today.replace(day=1)
    month_end = today.replace(day=monthrange(today.year, today.month)[1])
    monthly_stats = []
    try:
        months_count = max(1, min(int(request.GET.get("months_range", "6")), 12))
    except ValueError:
        months_count = 6

    for index in range(months_count - 1, -1, -1):
        current_date = today.replace(day=1) - timezone.timedelta(days=index * 30)
        month_start = current_date.replace(day=1)
        if month_start.month == 12:
            month_end = month_start.replace(year=month_start.year + 1, month=1, day=1) - timezone.timedelta(days=1)
        else:
            month_end = month_start.replace(month=month_start.month + 1, day=1) - timezone.timedelta(days=1)
        income = Transaction.objects.filter(user=user, transaction_type="INCOME", date__range=[month_start, month_end]).aggregate(total=Sum("amount"))["total"] or 0
        expense = Transaction.objects.filter(user=user, transaction_type="EXPENSE", date__range=[month_start, month_end]).aggregate(total=Sum("amount"))["total"] or 0
        monthly_stats.append({"label": f"{month_start.year}年{month_start.month}月", "income": float(income), "expense": float(expense)})

    total_balance = Account.objects.filter(user=user).aggregate(total=Sum("balance"))["total"] or 0
    monthly_income = Transaction.objects.filter(user=user, transaction_type="INCOME", date__range=[month_start, month_end]).aggregate(total=Sum("amount"))["total"] or 0
    monthly_expense = Transaction.objects.filter(user=user, transaction_type="EXPENSE", date__range=[month_start, month_end]).aggregate(total=Sum("amount"))["total"] or 0
    active_budgets = Budget.objects.filter(user=user, start_date__lte=today, end_date__gte=today)
    for budget in active_budgets:
        budget.percent = round(budget.spent / budget.amount * 100) if budget.amount > 0 else 0
    total_budget = active_budgets.aggregate(total=Sum("amount"))["total"] or 1
    total_spent = sum(budget.spent for budget in active_budgets)
    budget_percentage = total_spent / total_budget * 100 if total_budget > 0 else 0
    active_goals = FinancialGoal.objects.filter(user=user, status="IN_PROGRESS").order_by("target_date")[:3]
    for goal in active_goals:
        goal.percent = round(goal.current_amount / goal.target_amount * 100) if goal.target_amount > 0 else 0
    category_data = Transaction.objects.filter(user=user, transaction_type="EXPENSE", date__range=[today.replace(month=1, day=1), today], category__isnull=False).values("category__name").annotate(total=Sum("amount")).order_by("-total")

    return render(request, "app/dashboard.html", {
        "total_balance": total_balance,
        "monthly_income": monthly_income,
        "monthly_expense": monthly_expense,
        "budget_percentage": budget_percentage,
        "recent_transactions": Transaction.objects.filter(user=user).order_by("-date", "-created_at")[:5],
        "active_budgets": active_budgets,
        "active_goals": active_goals,
        "chart_data": {"monthly_stats": monthly_stats, "category_expenses": [{"category__name": item["category__name"], "total": float(item["total"])} for item in category_data]},
    })
