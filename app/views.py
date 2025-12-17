from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login, authenticate
from django.contrib import messages
from django.db.models import Sum, Q
from django.utils import timezone
from django.http import JsonResponse, HttpResponse
from datetime import timedelta
from calendar import monthrange
import json
import requests
from django.conf import settings
from django.core.paginator import Paginator

from EMS_final.EMS_final.settings import SILICONFLOW_MODEL # 模型名称
from .captcha_utils import check_code

from .models import (
    User,
    Account,
    Category,
    Transaction,
    Budget,
    FinancialGoal,
    UserProfile,
)
from .forms import (
    UserRegistrationForm,
    UserProfileForm,
    AccountForm,
    CategoryForm,
    TransactionForm,
    BudgetForm,
    FinancialGoalForm,
    DateRangeForm,
    CaptchaLoginForm,
)

# Create your views here.


# 验证码生成视图
def captcha_image(request):
    """生成验证码图片"""
    img_str, code = check_code()
    # 将验证码存储在session中
    request.session["captcha_code"] = code
    return JsonResponse({"image": f"data:image/png;base64,{img_str}"})


# 用户认证相关视图
def register(request):
    if request.method == "POST":
        form = UserRegistrationForm(request.POST)
        # 验证码验证
        user_captcha = request.POST.get("captcha", "").upper()
        session_captcha = request.session.get("captcha_code", "").upper()

        if not user_captcha or user_captcha != session_captcha:
            messages.error(request, "验证码不正确，请重新输入")
            return render(request, "registration/register.html", {"form": form})

        if form.is_valid():
            user = form.save()

            # 为新用户创建默认分类
            default_categories = [
                ("工资", "INCOME"),
                ("奖金", "INCOME"),
                ("投资收益", "INCOME"),
                ("其他收入", "INCOME"),
                ("餐饮", "EXPENSE"),
                ("购物", "EXPENSE"),
                ("交通", "EXPENSE"),
                ("住房", "EXPENSE"),
                ("医疗", "EXPENSE"),
                ("娱乐", "EXPENSE"),
                ("教育", "EXPENSE"),
                ("其他支出", "EXPENSE"),
            ]

            for name, cat_type in default_categories:
                Category.objects.create(user=user, name=name, category_type=cat_type)

            # 创建默认账户
            Account.objects.create(
                user=user,
                name="现金账户",
                account_type="CASH",
                balance=0,
                currency="CNY",
            )

            # 清除session中的验证码
            if "captcha_code" in request.session:
                del request.session["captcha_code"]

            login(request, user)
            messages.success(request, "账户创建成功，欢迎！")
            return redirect("dashboard")
    else:
        form = UserRegistrationForm()
        # 生成新的验证码
        img_str, code = check_code()
        request.session["captcha_code"] = code

    return render(
        request,
        "registration/register.html",
        {"form": form, "captcha_img": f"data:image/png;base64,{img_str}"},
    )


# 自定义登录视图，增加验证码功能
def login_view(request):
    if request.method == "POST":
        form = CaptchaLoginForm(request, data=request.POST)
        # 验证码验证
        user_captcha = request.POST.get("captcha", "").upper()
        session_captcha = request.session.get("captcha_code", "").upper()

        if not user_captcha or user_captcha != session_captcha:
            messages.error(request, "验证码不正确，请重新输入")
            # 生成新的验证码
            img_str, code = check_code()
            request.session["captcha_code"] = code
            return render(
                request,
                "registration/login.html",
                {"form": form, "captcha_img": f"data:image/png;base64,{img_str}"},
            )

        if form.is_valid():
            username = form.cleaned_data.get("username")
            password = form.cleaned_data.get("password")
            user = authenticate(username=username, password=password)
            if user is not None:
                login(request, user)
                # 清除session中的验证码
                if "captcha_code" in request.session:
                    del request.session["captcha_code"]

                # 重定向到下一页或者首页
                next_page = request.POST.get("next")
                if next_page and next_page.strip():
                    return redirect(next_page)
                else:
                    return redirect("dashboard")
        else:
            # 如果表单验证失败，生成新的验证码
            img_str, code = check_code()
            request.session["captcha_code"] = code
            return render(
                request,
                "registration/login.html",
                {"form": form, "captcha_img": f"data:image/png;base64,{img_str}"},
            )
    else:
        form = CaptchaLoginForm()
        # 生成新的验证码
        img_str, code = check_code()
        request.session["captcha_code"] = code

    return render(
        request,
        "registration/login.html",
        {"form": form, "captcha_img": f"data:image/png;base64,{img_str}"},
    )


# 刷新验证码的API
def refresh_captcha(request):
    img_str, code = check_code()
    request.session["captcha_code"] = code
    return JsonResponse({"image": f"data:image/png;base64,{img_str}"})


@login_required
def profile(request):
    try:
        profile = request.user.profile
    except UserProfile.DoesNotExist:
        profile = UserProfile.objects.create(user=request.user)

    if request.method == "POST":
        form = UserProfileForm(request.POST, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, "个人资料已更新")
            return redirect("profile")
    else:
        form = UserProfileForm(instance=profile)

    return render(request, "app/profile.html", {"form": form})


@login_required
def settings_view(request):
    return render(request, "app/settings.html")


# 仪表盘
@login_required
def dashboard(request):
    user = request.user
    today = timezone.now().date()

    # 获取当月的起止日期
    month_start = today.replace(day=1)
    month_end = today.replace(day=monthrange(today.year, today.month)[1])

    # 获取月度数据
    monthly_stats = []
    months_range = request.GET.get("months_range", "6")  # 默认6个月
    months_count = int(months_range)

    for i in range(months_count - 1, -1, -1):
        current_date = today.replace(day=1) - timezone.timedelta(days=i * 30)
        month_start = current_date.replace(day=1)
        if month_start.month == 12:
            month_end = month_start.replace(
                year=month_start.year + 1, month=1, day=1
            ) - timezone.timedelta(days=1)
        else:
            month_end = month_start.replace(
                month=month_start.month + 1, day=1
            ) - timezone.timedelta(days=1)

        # 获取当月收入
        income = (
            Transaction.objects.filter(
                user=user,
                transaction_type="INCOME",
                date__range=[month_start, month_end],
            ).aggregate(total=Sum("amount"))["total"]
            or 0
        )

        # 获取当月支出
        expense = (
            Transaction.objects.filter(
                user=user,
                transaction_type="EXPENSE",
                date__range=[month_start, month_end],
            ).aggregate(total=Sum("amount"))["total"]
            or 0
        )

        monthly_stats.append(
            {
                "label": f"{month_start.year}年{month_start.month}月",
                "income": float(income),
                "expense": float(expense),
            }
        )

    # 查询账户总余额
    total_balance = (
        Account.objects.filter(user=user).aggregate(total=Sum("balance"))["total"] or 0
    )

    # 查询当月收入和支出
    monthly_income = (
        Transaction.objects.filter(
            user=user, transaction_type="INCOME", date__range=[month_start, month_end]
        ).aggregate(total=Sum("amount"))["total"]
        or 0
    )

    monthly_expense = (
        Transaction.objects.filter(
            user=user, transaction_type="EXPENSE", date__range=[month_start, month_end]
        ).aggregate(total=Sum("amount"))["total"]
        or 0
    )

    # 计算预算使用率
    active_budgets = Budget.objects.filter(
        user=user, start_date__lte=today, end_date__gte=today
    )

    # 为每个预算对象添加 percent 字段
    for budget in active_budgets:
        if budget.amount > 0:
            budget.percent = round(budget.spent / budget.amount * 100)
        else:
            budget.percent = 0

    total_budget = (
        active_budgets.aggregate(total=Sum("amount"))["total"] or 1
    )  # 避免除以零
    total_spent = sum(budget.spent for budget in active_budgets)
    budget_percentage = (total_spent / total_budget) * 100 if total_budget > 0 else 0

    # 获取最近交易
    recent_transactions = Transaction.objects.filter(user=user).order_by(
        "-date", "-created_at"
    )[:5]

    # 获取活跃的财务目标
    active_goals = FinancialGoal.objects.filter(
        user=user, status="IN_PROGRESS"
    ).order_by("target_date")[:3]

    # 为每个目标对象添加 percent 字段
    for goal in active_goals:
        if goal.target_amount > 0:
            goal.percent = round(goal.current_amount / goal.target_amount * 100)
        else:
            goal.percent = 0

    # 获取支出分类数据（默认全年）
    year_start = today.replace(month=1, day=1)
    category_expenses = []

    # 查询支出分类数据
    category_data = (
        Transaction.objects.filter(
            user=user,
            transaction_type="EXPENSE",
            date__range=[year_start, today],
            category__isnull=False,
        )
        .values("category__name")
        .annotate(total=Sum("amount"))
        .order_by("-total")
    )

    # 转换为前端所需的格式
    for item in category_data:
        category_expenses.append(
            {"category__name": item["category__name"], "total": float(item["total"])}
        )

    context = {
        "total_balance": total_balance,
        "monthly_income": monthly_income,
        "monthly_expense": monthly_expense,
        "budget_percentage": budget_percentage,
        "recent_transactions": recent_transactions,
        "active_budgets": active_budgets,
        "active_goals": active_goals,
        "chart_data": {
            "monthly_stats": monthly_stats,
            "category_expenses": category_expenses,
        },
    }

    return render(request, "app/dashboard.html", context)


# 账户管理视图
@login_required
def accounts(request):
    accounts = Account.objects.filter(user=request.user).order_by("-is_active", "name")
    total_balance = (
        accounts.filter(is_active=True).aggregate(total=Sum("balance"))["total"] or 0
    )

    context = {"accounts": accounts, "total_balance": total_balance}

    return render(request, "app/accounts.html", context)


@login_required
def account_add(request):
    if request.method == "POST":
        form = AccountForm(request.POST)
        if form.is_valid():
            account = form.save(commit=False)
            account.user = request.user
            account.save()
            messages.success(request, f'账户 "{account.name}" 已创建')
            return redirect("accounts")
    else:
        form = AccountForm()

    return render(request, "app/account_form.html", {"form": form, "title": "添加账户"})


@login_required
def account_edit(request, pk):
    account = get_object_or_404(Account, pk=pk, user=request.user)

    if request.method == "POST":
        form = AccountForm(request.POST, instance=account)
        if form.is_valid():
            form.save()
            messages.success(request, f'账户 "{account.name}" 已更新')
            return redirect("accounts")
    else:
        form = AccountForm(instance=account)

    return render(
        request,
        "app/account_form.html",
        {"form": form, "title": "编辑账户", "account": account},
    )


@login_required
def account_toggle(request, pk):
    account = get_object_or_404(Account, pk=pk, user=request.user)
    account.is_active = not account.is_active
    account.save()

    status = "启用" if account.is_active else "禁用"
    messages.success(request, f'账户 "{account.name}" 已{status}')

    return redirect("accounts")


# 交易管理视图
@login_required
def transactions(request):
    # 初始化日期选择表单
    form = DateRangeForm(request.GET or None)

    # 设置默认日期范围（当月）
    today = timezone.now().date()
    start_date = today.replace(day=1)
    end_date = today.replace(day=monthrange(today.year, today.month)[1])

    # 如果表单有效，使用表单中的日期
    if form.is_valid():
        start_date = form.cleaned_data["start_date"]
        end_date = form.cleaned_data["end_date"]

    # 查询条件过滤
    transactions = (
        Transaction.objects.filter(
            user=request.user, date__range=[start_date, end_date]
        )
        .select_related("account", "category")
        .order_by("-date", "-created_at")
    )

    # 账户和分类筛选
    account_id = request.GET.get("account")
    category_id = request.GET.get("category")
    transaction_type = request.GET.get("type")
    search_query = request.GET.get("q")

    if account_id:
        transactions = transactions.filter(account_id=account_id)

    if category_id:
        transactions = transactions.filter(category_id=category_id)

    if transaction_type:
        transactions = transactions.filter(transaction_type=transaction_type)

    if search_query:
        transactions = transactions.filter(
            Q(description__icontains=search_query)
            | Q(amount__icontains=search_query)
            | Q(category__name__icontains=search_query)
        )

    # 计算期间收支统计
    income_total = (
        transactions.filter(transaction_type="INCOME").aggregate(total=Sum("amount"))[
            "total"
        ]
        or 0
    )
    expense_total = (
        transactions.filter(transaction_type="EXPENSE").aggregate(total=Sum("amount"))[
            "total"
        ]
        or 0
    )
    balance = income_total - expense_total

    # 添加分页功能，每页7个条目
    paginator = Paginator(transactions, 7)  # 每页显示7条记录
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    # 获取所有账户和分类，用于过滤选择
    accounts = Account.objects.filter(user=request.user, is_active=True)
    categories = Category.objects.filter(user=request.user)

    context = {
        "transactions": page_obj,  # 使用分页后的对象
        "form": form,
        "start_date": start_date,
        "end_date": end_date,
        "income_total": income_total,
        "expense_total": expense_total,
        "balance": balance,
        "accounts": accounts,
        "categories": categories,
        "selected_account": account_id,
        "selected_category": category_id,
        "selected_type": transaction_type,
        "search_query": search_query,
        "page_obj": page_obj,  # 传递分页对象到模板
    }

    return render(request, "app/transactions.html", context)


@login_required
def transaction_add(request):
    if request.method == "POST":
        form = TransactionForm(request.POST, user=request.user)
        if form.is_valid():
            transaction = form.save(commit=False)
            transaction.user = request.user
            transaction.save()

            # 更新账户余额
            account = transaction.account
            if transaction.transaction_type == "INCOME":
                account.balance += transaction.amount
            elif transaction.transaction_type == "EXPENSE":
                account.balance -= transaction.amount
            account.save()

            messages.success(request, "交易记录已添加")

            # 检查是否是"保存并添加另一个"
            if "save_and_add_another" in request.POST:
                return redirect("transactions_add")
            return redirect("transactions")
    else:
        form = TransactionForm(user=request.user)

    return render(
        request, "app/transaction_form.html", {"form": form, "title": "添加交易"}
    )


@login_required
def transaction_edit(request, pk):
    transaction = get_object_or_404(Transaction, pk=pk, user=request.user)
    old_amount = transaction.amount
    old_type = transaction.transaction_type
    old_account = transaction.account

    if request.method == "POST":
        form = TransactionForm(request.POST, user=request.user, instance=transaction)
        if form.is_valid():
            # 保存前更新原账户余额
            if old_type == "INCOME":
                old_account.balance -= old_amount
            elif old_type == "EXPENSE":
                old_account.balance += old_amount
            old_account.save()

            # 保存新交易
            new_transaction = form.save()

            # 更新新账户余额
            new_account = new_transaction.account
            if new_transaction.transaction_type == "INCOME":
                new_account.balance += new_transaction.amount
            elif new_transaction.transaction_type == "EXPENSE":
                new_account.balance -= new_transaction.amount
            new_account.save()

            messages.success(request, "交易记录已更新")
            return redirect("transactions")
    else:
        form = TransactionForm(user=request.user, instance=transaction)

    return render(
        request,
        "app/transaction_form.html",
        {"form": form, "title": "编辑交易", "transaction": transaction},
    )


@login_required
def transaction_delete(request, pk):
    transaction = get_object_or_404(Transaction, pk=pk, user=request.user)

    if request.method == "POST":
        # 更新账户余额
        account = transaction.account
        if transaction.transaction_type == "INCOME":
            account.balance -= transaction.amount
        elif transaction.transaction_type == "EXPENSE":
            account.balance += transaction.amount
        account.save()

        transaction.delete()
        messages.success(request, "交易记录已删除")
        return redirect("transactions")

    return render(
        request, "app/transaction_confirm_delete.html", {"transaction": transaction}
    )


# 预算管理视图
@login_required
def budgets(request):
    today = timezone.now().date()

    # 获取活跃和即将到来的预算
    active_budgets = Budget.objects.filter(
        user=request.user, start_date__lte=today, end_date__gte=today
    ).select_related("category")

    upcoming_budgets = Budget.objects.filter(
        user=request.user, start_date__gt=today
    ).select_related("category")

    past_budgets = (
        Budget.objects.filter(user=request.user, end_date__lt=today)
        .select_related("category")
        .order_by("-end_date")[:5]
    )

    # 计算总预算和已使用金额
    total_budget = active_budgets.aggregate(total=Sum("amount"))["total"] or 0
    total_spent = sum(budget.spent for budget in active_budgets)
    remaining = total_budget - total_spent

    # 计算总体进度百分比
    overall_percentage = (total_spent / total_budget) * 100 if total_budget > 0 else 0

    context = {
        "active_budgets": active_budgets,
        "upcoming_budgets": upcoming_budgets,
        "past_budgets": past_budgets,
        "total_budget": total_budget,
        "total_spent": total_spent,
        "remaining": remaining,
        "overall_percentage": overall_percentage,
    }

    return render(request, "app/budgets.html", context)


@login_required
def budget_add(request):
    if request.method == "POST":
        form = BudgetForm(request.POST, user=request.user)
        if form.is_valid():
            budget = form.save(commit=False)
            budget.user = request.user
            budget.save()
            messages.success(request, "预算已创建")
            return redirect("budgets")
    else:
        form = BudgetForm(user=request.user)

    return render(request, "app/budget_form.html", {"form": form, "title": "创建预算"})


@login_required
def budget_edit(request, pk):
    budget = get_object_or_404(Budget, pk=pk, user=request.user)

    if request.method == "POST":
        form = BudgetForm(request.POST, user=request.user, instance=budget)
        if form.is_valid():
            form.save()
            messages.success(request, "预算已更新")
            return redirect("budgets")
    else:
        form = BudgetForm(user=request.user, instance=budget)

    return render(
        request,
        "app/budget_form.html",
        {"form": form, "title": "编辑预算", "budget": budget},
    )


@login_required
def budget_delete(request, pk):
    budget = get_object_or_404(Budget, pk=pk, user=request.user)

    if request.method == "POST":
        budget.delete()
        messages.success(request, "预算已删除")
        return redirect("budgets")

    return render(request, "app/budget_confirm_delete.html", {"budget": budget})


# 财务目标管理视图
@login_required
def goals(request):
    in_progress = FinancialGoal.objects.filter(
        user=request.user, status="IN_PROGRESS"
    ).order_by("target_date")

    achieved = FinancialGoal.objects.filter(
        user=request.user, status="ACHIEVED"
    ).order_by("-updated_at")

    failed = FinancialGoal.objects.filter(
        user=request.user, status__in=["FAILED", "CANCELLED"]
    ).order_by("-updated_at")

    context = {"in_progress": in_progress, "achieved": achieved, "failed": failed}

    return render(request, "app/goals.html", context)


@login_required
def goal_add(request):
    if request.method == "POST":
        form = FinancialGoalForm(request.POST)
        if form.is_valid():
            goal = form.save(commit=False)
            goal.user = request.user
            goal.save()
            messages.success(request, "财务目标已创建")
            return redirect("goals")
    else:
        form = FinancialGoalForm()

    return render(
        request, "app/goal_form.html", {"form": form, "title": "创建财务目标"}
    )


@login_required
def goal_edit(request, pk):
    goal = get_object_or_404(FinancialGoal, pk=pk, user=request.user)

    if request.method == "POST":
        form = FinancialGoalForm(request.POST, instance=goal)
        if form.is_valid():
            form.save()
            messages.success(request, "财务目标已更新")
            return redirect("goals")
    else:
        form = FinancialGoalForm(instance=goal)

    return render(
        request,
        "app/goal_form.html",
        {"form": form, "title": "编辑财务目标", "goal": goal},
    )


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
        new_status = request.POST.get("status")
        if new_status in dict(FinancialGoal.GOAL_STATUS):
            goal.status = new_status
            goal.save()
            messages.success(request, "目标状态已更新")
        else:
            messages.error(request, "无效的状态值")

    return redirect("goals")


@login_required
def goal_update_progress(request, pk):
    goal = get_object_or_404(FinancialGoal, pk=pk, user=request.user)

    if request.method == "POST":
        try:
            amount = float(request.POST.get("amount", 0))
            goal.current_amount = amount

            # 自动更新状态
            if goal.current_amount >= goal.target_amount:
                goal.status = "ACHIEVED"

            goal.save()
            messages.success(request, "目标进度已更新")
        except ValueError:
            messages.error(request, "请输入有效的金额")

    return redirect("goals")


# 报表与分析视图
@login_required
def reports(request):
    form = DateRangeForm(request.GET or None)

    # 设置默认日期范围
    today = timezone.now().date()
    start_date = today - timedelta(days=30)
    end_date = today

    if form.is_valid():
        start_date = form.cleaned_data["start_date"]
        end_date = form.cleaned_data["end_date"]

    # 按分类统计支出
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

    # 按分类统计收入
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

    # 按日期统计收支
    daily_transactions = (
        Transaction.objects.filter(
            user=request.user, date__range=[start_date, end_date]
        )
        .values("date", "transaction_type")
        .annotate(total=Sum("amount"))
        .order_by("date")
    )

    # 处理日期数据用于图表
    dates = []
    income_data = []
    expense_data = []

    # 创建日期映射字典
    income_map = {}
    expense_map = {}

    for item in daily_transactions:
        date_str = item["date"].strftime("%Y-%m-%d")
        if date_str not in dates:
            dates.append(date_str)

        if item["transaction_type"] == "INCOME":
            income_map[date_str] = float(item["total"])
        else:
            expense_map[date_str] = float(item["total"])

    # 按日期顺序填充数据
    dates.sort()
    for date in dates:
        income_data.append(income_map.get(date, 0))
        expense_data.append(expense_map.get(date, 0))

    # 计算总计
    total_income = sum(income_data)
    total_expense = sum(expense_data)
    net_savings = total_income - total_expense
    saving_rate = (net_savings / total_income) * 100 if total_income > 0 else 0

    # 按账户统计余额
    account_balances = Account.objects.filter(user=request.user, is_active=True).values(
        "name", "balance", "account_type"
    )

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


# 分类管理视图
@login_required
def categories(request):
    income_categories = Category.objects.filter(
        user=request.user, category_type="INCOME"
    ).order_by("name")

    expense_categories = Category.objects.filter(
        user=request.user, category_type="EXPENSE"
    ).order_by("name")

    context = {
        "income_categories": income_categories,
        "expense_categories": expense_categories,
    }

    return render(request, "app/categories.html", context)


@login_required
def category_add(request):
    if request.method == "POST":
        form = CategoryForm(request.POST)
        if form.is_valid():
            category = form.save(commit=False)
            category.user = request.user
            category.save()
            messages.success(request, f'分类 "{category.name}" 已创建')
            return redirect("categories")
    else:
        form = CategoryForm()

    return render(
        request, "app/category_form.html", {"form": form, "title": "添加分类"}
    )


@login_required
def category_edit(request, pk):
    category = get_object_or_404(Category, pk=pk, user=request.user)

    if request.method == "POST":
        form = CategoryForm(request.POST, instance=category)
        if form.is_valid():
            form.save()
            messages.success(request, f'分类 "{category.name}" 已更新')
            return redirect("categories")
    else:
        form = CategoryForm(instance=category)

    return render(
        request,
        "app/category_form.html",
        {"form": form, "title": "编辑分类", "category": category},
    )


@login_required
def category_delete(request, pk):
    category = get_object_or_404(Category, pk=pk, user=request.user)

    # 检查是否有交易使用此分类
    has_transactions = Transaction.objects.filter(category=category).exists()
    has_budgets = Budget.objects.filter(category=category).exists()

    if request.method == "POST":
        if has_transactions or has_budgets:
            # 如果有关联数据，不删除而是显示错误
            messages.error(
                request, f'无法删除分类 "{category.name}"，因为它已被交易或预算使用'
            )
        else:
            category.delete()
            messages.success(request, f'分类 "{category.name}" 已删除')
        return redirect("categories")

    return render(
        request,
        "app/category_confirm_delete.html",
        {
            "category": category,
            "has_transactions": has_transactions,
            "has_budgets": has_budgets,
        },
    )


# AI财务助手视图
@login_required
def ai_assistant(request):
    if request.method == "POST":
        user_message = request.POST.get("message", "")

        # 获取或初始化会话历史
        chat_history = request.session.get("chat_history", [])
        # 限制历史记录长度，保留最近的10条对话
        if len(chat_history) > 20:  # 10问10答，共20条
            chat_history = chat_history[-20:]

        # 获取用户的财务数据
        user = request.user
        today = timezone.now().date()
        month_start = today.replace(day=1)
        month_end = today.replace(day=monthrange(today.year, today.month)[1])

        # 获取用户的财务概览
        total_balance = (
            Account.objects.filter(user=user, is_active=True).aggregate(
                total=Sum("balance")
            )["total"]
            or 0
        )

        monthly_income = (
            Transaction.objects.filter(
                user=user,
                transaction_type="INCOME",
                date__range=[month_start, month_end],
            ).aggregate(total=Sum("amount"))["total"]
            or 0
        )

        monthly_expense = (
            Transaction.objects.filter(
                user=user,
                transaction_type="EXPENSE",
                date__range=[month_start, month_end],
            ).aggregate(total=Sum("amount"))["total"]
            or 0
        )

        # 构建上下文信息
        context = {
            "total_balance": total_balance,
            "monthly_income": monthly_income,
            "monthly_expense": monthly_expense,
            "month": today.strftime("%Y年%m月"),
        }

        # 构建提示词
        prompt = f"""以下是用户的财务情况：
总资产余额：{total_balance}元
{context["month"]}收入：{monthly_income}元
{context["month"]}支出：{monthly_expense}元

你是一个专业的财务助手，擅长分析个人财务状况。
你只在用户咨询财务相关问题时提出财务建议，否则你照常回答。
如果用户咨询财务相关问题，请根据用户的财务情况，提供专业、实用的建议，语言简洁明了，突出重点。

以下是本轮对话历史：
{chr(10).join([f"{'用户' if i % 2 == 0 else 'AI助手'}: {msg}" for i, msg in enumerate(chat_history)])}

用户问题：{user_message}"""

        try:
            # 调用硅基流动API
            print(f"正在调用API，使用密钥: {settings.SILICONFLOW_API_KEY[:10]}...")

            payload = {
                "model": SILICONFLOW_MODEL,
                "stream": False,
                "max_tokens": 512,
                # "enable_thinking": False,
                "thinking_budget": 4096,
                "min_p": 0.05,
                "temperature": 0.7,
                "top_p": 0.7,
                "top_k": 50,
                "frequency_penalty": 0.5,
                "n": 1,
                "stop": [],
                "messages": [
                    {
                        "role": "system",
                        "content": "你是一个专业的财务助手，擅长分析个人财务状况。你只在用户咨询财务相关问题时提出财务建议，否则你照常回答。",
                    },
                    {"role": "user", "content": prompt},
                ],
            }

            headers = {
                "Authorization": f"Bearer {settings.SILICONFLOW_API_KEY}",
                "Content-Type": "application/json",
            }

            response = requests.post(
                "https://api.siliconflow.cn/v1/chat/completions",
                json=payload,
                headers=headers,
                timeout=30,
            )

            # print(f"API响应状态码: {response.status_code}")
            # print(f"API响应内容: {response.text}")

            if response.status_code == 200:
                ai_response = response.json()["choices"][0]["message"]["content"]
                # 将新的对话添加到历史记录
                chat_history.extend([user_message, ai_response])
                request.session["chat_history"] = chat_history
            else:
                print(f"API错误: {response.status_code} - {response.text}")
                ai_response = "抱歉，我现在无法回答您的问题。请稍后再试。"

        except requests.exceptions.RequestException as e:
            print(f"请求异常: {str(e)}")
            ai_response = "抱歉，网络连接出现问题。请稍后再试。"
        except json.JSONDecodeError as e:
            print(f"JSON解析错误: {str(e)}")
            ai_response = "抱歉，服务器响应格式错误。请稍后再试。"
        except Exception as e:
            print(f"未知错误: {str(e)}")
            ai_response = "抱歉，系统出现错误。请稍后再试。"

        return JsonResponse({"response": ai_response})

    return render(request, "app/ai_assistant.html")


"""清除ai对话记忆：
python manage.py shell
from django.contrib.sessions.models import Session
Session.objects.all().delete()"""
