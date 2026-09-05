import json
from datetime import timedelta

from django.contrib.auth.decorators import login_required
from django.db.models import Sum
from django.shortcuts import render
from django.utils import timezone

from ..forms import DateRangeForm
from ..models import Account, Transaction


@login_required
def reports(request):
    form = DateRangeForm(request.GET or None)

    today = timezone.now().date()
    start_date = today - timedelta(days=30)
    end_date = today

    if form.is_valid():
        start_date = form.cleaned_data["start_date"]
        end_date = form.cleaned_data["end_date"]

    expense_by_category = (
        Transaction.objects.filter(
            user=request.user,
            transaction_type="EXPENSE",
            date__range=[start_date, end_date],
        )
        .values("category__name")
        .annotate(total=Sum("amount"))
        .order_by("-total")
    )
    income_by_category = (
        Transaction.objects.filter(
            user=request.user,
            transaction_type="INCOME",
            date__range=[start_date, end_date],
            category__isnull=False,
        )
        .values("category__name")
        .annotate(total=Sum("amount"))
        .order_by("-total")
    )
    daily_transactions = (
        Transaction.objects.filter(
            user=request.user, date__range=[start_date, end_date]
        )
        .values("date", "transaction_type")
        .annotate(total=Sum("amount"))
        .order_by("date")
    )

    income_map = {}
    expense_map = {}
    for item in daily_transactions:
        date_key = item["date"].strftime("%Y-%m-%d")
        if item["transaction_type"] == "INCOME":
            income_map[date_key] = float(item["total"])
        else:
            expense_map[date_key] = float(item["total"])

    dates = sorted(set(income_map) | set(expense_map))
    income_data = [income_map.get(date, 0) for date in dates]
    expense_data = [expense_map.get(date, 0) for date in dates]

    total_income = sum(income_data)
    total_expense = sum(expense_data)
    net_savings = total_income - total_expense
    saving_rate = (net_savings / total_income) * 100 if total_income > 0 else 0
    account_balances = Account.objects.filter(
        user=request.user, is_active=True
    ).values("name", "balance", "account_type")

    context = {
        "form": form,
        "start_date": start_date,
        "end_date": end_date,
        "expense_by_category": expense_by_category,
        "income_by_category": income_by_category,
        "chart_dates": json.dumps(dates),
        "chart_income": json.dumps(income_data),
        "chart_expense": json.dumps(expense_data),
        "total_income": total_income,
        "total_expense": total_expense,
        "net_savings": net_savings,
        "saving_rate": saving_rate,
        "account_balances": account_balances,
    }

    return render(request, "app/reports.html", context)
