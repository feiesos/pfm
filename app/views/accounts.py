from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render

from ..forms import AccountForm
from ..models import Account


@login_required
def accounts(request):
    account_list = Account.objects.filter(user=request.user).order_by("-is_active", "name")
    total_balance = account_list.filter(is_active=True).aggregate(total=Sum("balance"))["total"] or 0
    return render(request, "app/accounts.html", {"accounts": account_list, "total_balance": total_balance})


@login_required
def account_add(request):
    form = AccountForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        account = form.save(commit=False)
        account.user = request.user
        account.save()
        messages.success(request, f'账户 "{account.name}" 已创建')
        return redirect("accounts")
    return render(request, "app/account_form.html", {"form": form, "title": "添加账户"})


@login_required
def account_edit(request, pk):
    account = get_object_or_404(Account, pk=pk, user=request.user)
    form = AccountForm(request.POST or None, instance=account)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f'账户 "{account.name}" 已更新')
        return redirect("accounts")
    return render(request, "app/account_form.html", {"form": form, "title": "编辑账户", "account": account})


@login_required
def account_toggle(request, pk):
    account = get_object_or_404(Account, pk=pk, user=request.user)
    account.is_active = not account.is_active
    account.save(update_fields=["is_active"])
    messages.success(request, f'账户 "{account.name}" 已{"启用" if account.is_active else "禁用"}')
    return redirect("accounts")
