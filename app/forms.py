from django import forms
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib.auth.models import User
from .models import Account, Category, Transaction, Budget, FinancialGoal, UserProfile
from django.utils import timezone

class CaptchaLoginForm(AuthenticationForm):
    """使用验证码的登录表单"""
    captcha = forms.CharField(
        label='验证码',
        max_length=5,
        required=True,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '请输入验证码'})
    )

class UserRegistrationForm(UserCreationForm):
    email = forms.EmailField(required=True)
    captcha = forms.CharField(
        label='验证码',
        max_length=5,
        required=True,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '请输入验证码'})
    )
    
    class Meta:
        model = User
        fields = ('username', 'email', 'password1', 'password2', 'captcha')
    
    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        if commit:
            user.save()
            # 创建用户个人资料
            UserProfile.objects.create(user=user)
        return user

class UserProfileForm(forms.ModelForm):
    first_name = forms.CharField(max_length=30, required=False)
    last_name = forms.CharField(max_length=30, required=False)
    email = forms.EmailField(required=True)
    
    class Meta:
        model = UserProfile
        fields = ('preferred_currency', 'monthly_income', 'preferred_language')
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.user:
            self.fields['first_name'].initial = self.instance.user.first_name
            self.fields['last_name'].initial = self.instance.user.last_name
            self.fields['email'].initial = self.instance.user.email
    
    def save(self, commit=True):
        profile = super().save(commit=False)
        if commit:
            # 更新User模型数据
            user = profile.user
            user.first_name = self.cleaned_data['first_name']
            user.last_name = self.cleaned_data['last_name']
            user.email = self.cleaned_data['email']
            user.save()
            profile.save()
        return profile

class AccountForm(forms.ModelForm):
    class Meta:
        model = Account
        fields = ('name', 'account_type', 'balance', 'currency')
        widgets = {
            'balance': forms.NumberInput(attrs={'step': '0.01'}),
        }

class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ('name', 'category_type', 'icon')
        widgets = {
            'icon': forms.TextInput(attrs={'placeholder': 'fa-shopping-cart'}),
        }

class TransactionForm(forms.ModelForm):
    class Meta:
        model = Transaction
        fields = ('account', 'category', 'amount', 'transaction_type', 'description', 'date')
        widgets = {
            'date': forms.DateInput(attrs={'type': 'date'}),
            'amount': forms.NumberInput(attrs={'step': '0.01'}),
            'description': forms.TextInput(attrs={'placeholder': '描述交易内容'}),
        }
    
    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        if user:
            self.fields['account'].queryset = Account.objects.filter(user=user, is_active=True)
            self.fields['category'].queryset = Category.objects.filter(user=user)
        
        # 默认日期为今天
        if not self.instance.pk:
            self.fields['date'].initial = timezone.now().date()

class BudgetForm(forms.ModelForm):
    class Meta:
        model = Budget
        fields = ('category', 'amount', 'start_date', 'end_date')
        widgets = {
            'start_date': forms.DateInput(attrs={'type': 'date'}),
            'end_date': forms.DateInput(attrs={'type': 'date'}),
            'amount': forms.NumberInput(attrs={'step': '0.01'}),
        }
    
    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        if user:
            # 只显示支出类别
            self.fields['category'].queryset = Category.objects.filter(
                user=user, category_type='EXPENSE'
            )
        
        # 默认日期范围为当月
        if not self.instance.pk:
            today = timezone.now().date()
            self.fields['start_date'].initial = today.replace(day=1)
            # 获取当月的最后一天
            if today.month == 12:
                last_day = today.replace(year=today.year + 1, month=1, day=1)
            else:
                last_day = today.replace(month=today.month + 1, day=1)
            self.fields['end_date'].initial = last_day - timezone.timedelta(days=1)

class FinancialGoalForm(forms.ModelForm):
    class Meta:
        model = FinancialGoal
        fields = ('name', 'goal_type', 'target_amount', 'current_amount', 
                 'start_date', 'target_date', 'description')
        widgets = {
            'start_date': forms.DateInput(attrs={'type': 'date'}),
            'target_date': forms.DateInput(attrs={'type': 'date'}),
            'target_amount': forms.NumberInput(attrs={'step': '0.01'}),
            'current_amount': forms.NumberInput(attrs={'step': '0.01'}),
            'description': forms.Textarea(attrs={'rows': 3}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # 默认开始日期为今天
        if not self.instance.pk:
            self.fields['start_date'].initial = timezone.now().date()

class DateRangeForm(forms.Form):
    """日期范围选择表单，用于报表和筛选"""
    start_date = forms.DateField(
        label='开始日期',
        widget=forms.DateInput(attrs={'type': 'date'})
    )
    end_date = forms.DateField(
        label='结束日期',
        widget=forms.DateInput(attrs={'type': 'date'})
    )
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # 默认显示当月
        today = timezone.now().date()
        self.fields['start_date'].initial = today.replace(day=1)
        if today.month == 12:
            last_day = today.replace(year=today.year + 1, month=1, day=1)
        else:
            last_day = today.replace(month=today.month + 1, day=1)
        self.fields['end_date'].initial = last_day - timezone.timedelta(days=1)
    
    def clean(self):
        cleaned_data = super().clean()
        start_date = cleaned_data.get('start_date')
        end_date = cleaned_data.get('end_date')
        
        if start_date and end_date and start_date > end_date:
            raise forms.ValidationError('开始日期不能晚于结束日期')
        
        return cleaned_data