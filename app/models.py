from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone

class Account(models.Model):
    """账户模型 - 记录用户的各种资金账户"""
    ACCOUNT_TYPES = (
        ('CASH', '现金'),
        ('BANK', '银行账户'),
        ('CREDIT', '信用卡'),
        ('INVESTMENT', '投资账户'),
        ('OTHER', '其他'),
    )
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='accounts')
    name = models.CharField(max_length=100)
    account_type = models.CharField(max_length=20, choices=ACCOUNT_TYPES)
    balance = models.DecimalField(max_digits=12, decimal_places=2, default=0.00)
    currency = models.CharField(max_length=3, default='CNY')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"{self.name} ({self.get_account_type_display()})"

class Category(models.Model):
    """交易分类"""
    CATEGORY_TYPES = (
        ('INCOME', '收入'),
        ('EXPENSE', '支出'),
    )
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='categories')
    name = models.CharField(max_length=100)
    category_type = models.CharField(max_length=10, choices=CATEGORY_TYPES)
    icon = models.CharField(max_length=50, blank=True, null=True)
    
    def __str__(self):
        return f"{self.name} ({self.get_category_type_display()})"
    
    class Meta:
        verbose_name_plural = "Categories"

class Transaction(models.Model):
    """交易记录"""
    TRANSACTION_TYPES = (
        ('INCOME', '收入'),
        ('EXPENSE', '支出'),
        ('TRANSFER', '转账'),
    )
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='transactions')
    account = models.ForeignKey(Account, on_delete=models.CASCADE, related_name='transactions')
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True, related_name='transactions')
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    transaction_type = models.CharField(max_length=10, choices=TRANSACTION_TYPES)
    description = models.CharField(max_length=255, blank=True)
    date = models.DateField(default=timezone.now)
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"{self.get_transaction_type_display()}: {self.amount} - {self.description}"

class Budget(models.Model):
    """预算模型"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='budgets')
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name='budgets')
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    start_date = models.DateField()
    end_date = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"Budget for {self.category.name}: {self.amount}"
    
    @property
    def is_active(self):
        today = timezone.now().date()
        return self.start_date <= today <= self.end_date
    
    @property
    def spent(self):
        if self.category.category_type != 'EXPENSE':
            return 0
            
        transactions = Transaction.objects.filter(
            user=self.user,
            category=self.category,
            transaction_type='EXPENSE',
            date__range=(self.start_date, self.end_date)
        )
        return sum(t.amount for t in transactions)
    
    @property
    def remaining(self):
        return self.amount - self.spent
        
    @property
    def percentage(self):
        """计算预算使用百分比"""
        if self.amount == 0:
            return 0
        return (self.spent / self.amount) * 100

class FinancialGoal(models.Model):
    """财务目标模型"""
    GOAL_TYPES = (
        ('SAVING', '储蓄'),
        ('DEBT', '债务偿还'),
        ('INVESTMENT', '投资'),
        ('OTHER', '其他'),
    )
    
    GOAL_STATUS = (
        ('IN_PROGRESS', '进行中'),
        ('ACHIEVED', '已达成'),
        ('FAILED', '未达成'),
        ('CANCELLED', '已取消'),
    )
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='financial_goals')
    name = models.CharField(max_length=100)
    goal_type = models.CharField(max_length=20, choices=GOAL_TYPES)
    target_amount = models.DecimalField(max_digits=12, decimal_places=2)
    current_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0.00)
    start_date = models.DateField(default=timezone.now)
    target_date = models.DateField()
    status = models.CharField(max_length=20, choices=GOAL_STATUS, default='IN_PROGRESS')
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"{self.name} - {self.get_goal_type_display()}"
    
    @property
    def progress_percentage(self):
        if self.target_amount == 0:
            return 100
        return int((self.current_amount / self.target_amount) * 100)

class UserProfile(models.Model):
    """用户个人资料扩展"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    preferred_currency = models.CharField(max_length=3, default='CNY')
    monthly_income = models.DecimalField(max_digits=12, decimal_places=2, default=0.00, null=True, blank=True)
    preferred_language = models.CharField(max_length=10, default='zh-cn')
    
    def __str__(self):
        return f"Profile for {self.user.username}"
