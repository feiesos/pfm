from django.contrib import messages
from django.contrib.auth import authenticate, login
from django.http import JsonResponse
from django.shortcuts import redirect, render

from ..utils.captcha import check_code
from ..forms import CaptchaLoginForm, UserRegistrationForm
from ..models import Account, Category


def captcha_image(request):
    image, code = check_code()
    request.session["captcha_code"] = code
    return JsonResponse({"image": f"data:image/png;base64,{image}"})


def register(request):
    if request.method == "POST":
        form = UserRegistrationForm(request.POST)
        user_captcha = request.POST.get("captcha", "").upper()
        session_captcha = request.session.get("captcha_code", "").upper()

        if not user_captcha or user_captcha != session_captcha:
            messages.error(request, "验证码不正确，请重新输入")
            return render(request, "registration/register.html", {"form": form})

        if form.is_valid():
            user = form.save()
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
            Category.objects.bulk_create(
                [
                    Category(user=user, name=name, category_type=category_type)
                    for name, category_type in default_categories
                ]
            )
            Account.objects.create(
                user=user,
                name="现金账户",
                account_type="CASH",
                balance=0,
                currency="CNY",
            )
            request.session.pop("captcha_code", None)
            login(request, user)
            messages.success(request, "账户创建成功，欢迎！")
            return redirect("dashboard")
    else:
        form = UserRegistrationForm()
        image, code = check_code()
        request.session["captcha_code"] = code

    return render(
        request,
        "registration/register.html",
        {"form": form, "captcha_img": f"data:image/png;base64,{image}"},
    )


def login_view(request):
    if request.method == "POST":
        form = CaptchaLoginForm(request, data=request.POST)
        user_captcha = request.POST.get("captcha", "").upper()
        session_captcha = request.session.get("captcha_code", "").upper()

        if not user_captcha or user_captcha != session_captcha:
            messages.error(request, "验证码不正确，请重新输入")
            image, code = check_code()
            request.session["captcha_code"] = code
            return render(
                request,
                "registration/login.html",
                {"form": form, "captcha_img": f"data:image/png;base64,{image}"},
            )

        if form.is_valid():
            username = form.cleaned_data.get("username")
            password = form.cleaned_data.get("password")
            user = authenticate(username=username, password=password)
            if user is not None:
                login(request, user)
                request.session.pop("captcha_code", None)
                next_page = request.POST.get("next")
                return redirect(next_page) if next_page and next_page.strip() else redirect("dashboard")

        image, code = check_code()
        request.session["captcha_code"] = code
        return render(
            request,
            "registration/login.html",
            {"form": form, "captcha_img": f"data:image/png;base64,{image}"},
        )
    else:
        form = CaptchaLoginForm()
        image, code = check_code()
        request.session["captcha_code"] = code

    return render(
        request,
        "registration/login.html",
        {"form": form, "captcha_img": f"data:image/png;base64,{image}"},
    )


def refresh_captcha(request):
    image, code = check_code()
    request.session["captcha_code"] = code
    return JsonResponse({"image": f"data:image/png;base64,{image}"})
