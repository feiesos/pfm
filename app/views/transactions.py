from calendar import monthrange

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from ..forms import DateRangeForm, TransactionForm
from ..models import Account, Category, Transaction
from ..services.transaction_service import create_transaction, delete_transaction, update_transaction


@login_required
def transactions(request):
    form = DateRangeForm(request.GET or None)
    today = timezone.now().date()
    start_date = today.replace(day=1)
    end_date = today.replace(day=monthrange(today.year, today.month)[1])
    if form.is_valid():
        start_date, end_date = form.cleaned_data["start_date"], form.cleaned_data["end_date"]
    transaction_list = Transaction.objects.filter(user=request.user, date__range=[start_date, end_date]).select_related("account", "category").order_by("-date", "-created_at")
    account_id, category_id = request.GET.get("account"), request.GET.get("category")
    transaction_type, search_query = request.GET.get("type"), request.GET.get("q")
    if account_id:
        transaction_list = transaction_list.filter(account_id=account_id)
    if category_id:
        transaction_list = transaction_list.filter(category_id=category_id)
    if transaction_type:
        transaction_list = transaction_list.filter(transaction_type=transaction_type)
    if search_query:
        transaction_list = transaction_list.filter(Q(description__icontains=search_query) | Q(amount__icontains=search_query) | Q(category__name__icontains=search_query))
    income_total = transaction_list.filter(transaction_type="INCOME").aggregate(total=Sum("amount"))["total"] or 0
    expense_total = transaction_list.filter(transaction_type="EXPENSE").aggregate(total=Sum("amount"))["total"] or 0
    page_obj = Paginator(transaction_list, 7).get_page(request.GET.get("page"))
    return render(request, "app/transactions.html", {"transactions": page_obj, "form": form, "start_date": start_date, "end_date": end_date, "income_total": income_total, "expense_total": expense_total, "balance": income_total - expense_total, "accounts": Account.objects.filter(user=request.user, is_active=True), "categories": Category.objects.filter(user=request.user), "selected_account": account_id, "selected_category": category_id, "selected_type": transaction_type, "search_query": search_query, "page_obj": page_obj})


@login_required
def transaction_add(request):
    form = TransactionForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        create_transaction(user=request.user, form=form)
        messages.success(request, "交易记录已添加")
        return redirect("transactions_add" if "save_and_add_another" in request.POST else "transactions")
    return render(request, "app/transaction_form.html", {"form": form, "title": "添加交易"})


@login_required
def transaction_edit(request, pk):
    transaction = get_object_or_404(Transaction, pk=pk, user=request.user)
    form = TransactionForm(request.POST or None, user=request.user, instance=transaction)
    if request.method == "POST" and form.is_valid():
        update_transaction(transaction=transaction, form=form)
        messages.success(request, "交易记录已更新")
        return redirect("transactions")
    return render(request, "app/transaction_form.html", {"form": form, "title": "编辑交易", "transaction": transaction})


@login_required
def transaction_delete(request, pk):
    transaction = get_object_or_404(Transaction, pk=pk, user=request.user)
    if request.method == "POST":
        delete_transaction(transaction)
        messages.success(request, "交易记录已删除")
        return redirect("transactions")
    return render(request, "app/transaction_confirm_delete.html", {"transaction": transaction})
