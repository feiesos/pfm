"""
URL configuration for the project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path
from django.contrib.auth import views as auth_views
from django.conf import settings
from django.conf.urls.static import static
from app.views.accounts import account_add, account_edit, account_toggle, accounts
from app.views.ai import ai_assistant
from app.views.authentication import login_view, refresh_captcha, register
from app.views.budgets import budget_add, budget_delete, budget_edit, budgets
from app.views.categories import categories, category_add, category_delete, category_edit
from app.views.dashboard import dashboard
from app.views.goals import goal_add, goal_delete, goal_edit, goal_update_progress, goal_update_status, goals
from app.views.profile import profile, settings_view
from app.views.reports import reports
from app.views.transactions import transaction_add, transaction_delete, transaction_edit, transactions

urlpatterns = [
    path('admin/', admin.site.urls),
    
    # 认证相关URL
    path('login/', login_view, name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('register/', register, name='register'),
    path('refresh-captcha/', refresh_captcha, name='refresh_captcha'),
    path('password_reset/', auth_views.PasswordResetView.as_view(
        template_name='registration/password_reset_form.html',
        email_template_name='registration/password_reset_email.html',
        subject_template_name='registration/password_reset_subject.txt'
    ), name='password_reset'),
    path('password_reset/done/', auth_views.PasswordResetDoneView.as_view(
        template_name='registration/password_reset_done.html'
    ), name='password_reset_done'),
    path('reset/<uidb64>/<token>/', auth_views.PasswordResetConfirmView.as_view(
        template_name='registration/password_reset_confirm.html'
    ), name='password_reset_confirm'),
    path('reset/done/', auth_views.PasswordResetCompleteView.as_view(
        template_name='registration/password_reset_complete.html'
    ), name='password_reset_complete'),
    
    # 仪表盘
    path('', dashboard, name='dashboard'),
    
    # 个人资料和设置
    path('profile/', profile, name='profile'),
    path('settings/', settings_view, name='settings'),
    
    # 账户管理
    path('accounts/', accounts, name='accounts'),
    path('accounts/add/', account_add, name='account_add'),
    path('accounts/<int:pk>/edit/', account_edit, name='account_edit'),
    path('accounts/<int:pk>/toggle/', account_toggle, name='account_toggle'),
    
    # 交易管理
    path('transactions/', transactions, name='transactions'),
    path('transactions/add/', transaction_add, name='transactions_add'),
    path('transactions/<int:pk>/edit/', transaction_edit, name='transaction_edit'),
    path('transactions/<int:pk>/delete/', transaction_delete, name='transaction_delete'),
    
    # AI财务助手
    path('ai-assistant/', ai_assistant, name='ai_assistant'),
    
    # 预算管理
    path('budgets/', budgets, name='budgets'),
    path('budgets/add/', budget_add, name='budgets_add'),
    path('budgets/<int:pk>/edit/', budget_edit, name='budget_edit'),
    path('budgets/<int:pk>/delete/', budget_delete, name='budget_delete'),
    
    # 财务目标管理
    path('goals/', goals, name='goals'),
    path('goals/add/', goal_add, name='goals_add'),
    path('goals/<int:pk>/edit/', goal_edit, name='goal_edit'),
    path('goals/<int:pk>/delete/', goal_delete, name='goal_delete'),
    path('goals/<int:pk>/update-status/', goal_update_status, name='goal_update_status'),
    path('goals/<int:pk>/update-progress/', goal_update_progress, name='goal_update_progress'),
    
    # 报表与分析
    path('reports/', reports, name='reports'),
    
    # 分类管理
    path('categories/', categories, name='categories'),
    path('categories/add/', category_add, name='category_add'),
    path('categories/<int:pk>/edit/', category_edit, name='category_edit'),
    path('categories/<int:pk>/delete/', category_delete, name='category_delete'),
]

# 添加媒体文件支持
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
