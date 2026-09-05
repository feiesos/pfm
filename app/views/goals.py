from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from ..forms import FinancialGoalForm
from ..models import FinancialGoal


@login_required
def goals(request):
    return render(request, "app/goals.html", {
        "in_progress": FinancialGoal.objects.filter(user=request.user, status="IN_PROGRESS").order_by("target_date"),
        "achieved": FinancialGoal.objects.filter(user=request.user, status="ACHIEVED").order_by("-updated_at"),
        "failed": FinancialGoal.objects.filter(user=request.user, status__in=["FAILED", "CANCELLED"]).order_by("-updated_at"),
    })


@login_required
def goal_add(request):
    form = FinancialGoalForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        goal = form.save(commit=False)
        goal.user = request.user
        goal.save()
        messages.success(request, "财务目标已创建")
        return redirect("goals")
    return render(request, "app/goal_form.html", {"form": form, "title": "创建财务目标"})


@login_required
def goal_edit(request, pk):
    goal = get_object_or_404(FinancialGoal, pk=pk, user=request.user)
    form = FinancialGoalForm(request.POST or None, instance=goal)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "财务目标已更新")
        return redirect("goals")
    return render(request, "app/goal_form.html", {"form": form, "title": "编辑财务目标", "goal": goal})


@login_required
def goal_delete(request, pk):
    goal = get_object_or_404(FinancialGoal, pk=pk, user=request.user)
    if request.method == "POST":
        goal.delete()
        messages.success(request, "财务目标已删除")
        return redirect("goals")
    return render(request, "app/goal_confirm_delete.html", {"goal": goal})


@login_required
def goal_update_status(request, pk):
    goal = get_object_or_404(FinancialGoal, pk=pk, user=request.user)
    if request.method == "POST":
        status = request.POST.get("status")
        if status in dict(FinancialGoal.GOAL_STATUS):
            goal.status = status
            goal.save(update_fields=["status", "updated_at"])
            messages.success(request, "目标状态已更新")
        else:
            messages.error(request, "无效的状态值")
    return redirect("goals")


@login_required
def goal_update_progress(request, pk):
    goal = get_object_or_404(FinancialGoal, pk=pk, user=request.user)
    if request.method == "POST":
        try:
            goal.current_amount = Decimal(request.POST.get("amount", "0"))
            if goal.current_amount >= goal.target_amount:
                goal.status = "ACHIEVED"
            goal.save(update_fields=["current_amount", "status", "updated_at"])
            messages.success(request, "目标进度已更新")
        except (InvalidOperation, TypeError):
            messages.error(request, "请输入有效的金额")
    return redirect("goals")
