from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from ..forms import CategoryForm
from ..models import Budget, Category, Transaction


@login_required
def categories(request):
    return render(request, "app/categories.html", {
        "income_categories": Category.objects.filter(user=request.user, category_type="INCOME").order_by("name"),
        "expense_categories": Category.objects.filter(user=request.user, category_type="EXPENSE").order_by("name"),
    })


@login_required
def category_add(request):
    form = CategoryForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        category = form.save(commit=False)
        category.user = request.user
        category.save()
        messages.success(request, f'分类 "{category.name}" 已创建')
        return redirect("categories")
    return render(request, "app/category_form.html", {"form": form, "title": "添加分类"})


@login_required
def category_edit(request, pk):
    category = get_object_or_404(Category, pk=pk, user=request.user)
    form = CategoryForm(request.POST or None, instance=category)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f'分类 "{category.name}" 已更新')
        return redirect("categories")
    return render(request, "app/category_form.html", {"form": form, "title": "编辑分类", "category": category})


@login_required
def category_delete(request, pk):
    category = get_object_or_404(Category, pk=pk, user=request.user)
    has_transactions = Transaction.objects.filter(category=category).exists()
    has_budgets = Budget.objects.filter(category=category).exists()
    if request.method == "POST":
        if has_transactions or has_budgets:
            messages.error(request, f'无法删除分类 "{category.name}"，因为它已被交易或预算使用')
        else:
            category.delete()
            messages.success(request, f'分类 "{category.name}" 已删除')
        return redirect("categories")
    return render(request, "app/category_confirm_delete.html", {"category": category, "has_transactions": has_transactions, "has_budgets": has_budgets})
