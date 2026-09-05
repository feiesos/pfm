from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from ..forms import BudgetForm
from ..models import Budget


@login_required
def budgets(request):
    today = timezone.now().date()
    active = Budget.objects.filter(user=request.user, start_date__lte=today, end_date__gte=today).select_related("category")
    upcoming = Budget.objects.filter(user=request.user, start_date__gt=today).select_related("category")
    past = Budget.objects.filter(user=request.user, end_date__lt=today).select_related("category").order_by("-end_date")[:5]
    total_budget = active.aggregate(total=Sum("amount"))["total"] or 0
    total_spent = sum(budget.spent for budget in active)
    return render(request, "app/budgets.html", {"active_budgets": active, "upcoming_budgets": upcoming, "past_budgets": past, "total_budget": total_budget, "total_spent": total_spent, "remaining": total_budget - total_spent, "overall_percentage": total_spent / total_budget * 100 if total_budget > 0 else 0})


@login_required
def budget_add(request):
    form = BudgetForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        budget = form.save(commit=False)
        budget.user = request.user
        budget.save()
        messages.success(request, "预算已创建")
        return redirect("budgets")
    return render(request, "app/budget_form.html", {"form": form, "title": "创建预算"})


@login_required
def budget_edit(request, pk):
    budget = get_object_or_404(Budget, pk=pk, user=request.user)
    form = BudgetForm(request.POST or None, user=request.user, instance=budget)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "预算已更新")
        return redirect("budgets")
    return render(request, "app/budget_form.html", {"form": form, "title": "编辑预算", "budget": budget})


@login_required
def budget_delete(request, pk):
    budget = get_object_or_404(Budget, pk=pk, user=request.user)
    if request.method == "POST":
        budget.delete()
        messages.success(request, "预算已删除")
        return redirect("budgets")
    return render(request, "app/budget_confirm_delete.html", {"budget": budget})
