from decimal import Decimal

from django.db import transaction as db_transaction

from ..models import Transaction


def _balance_delta(transaction):
    if transaction.transaction_type == "INCOME":
        return transaction.amount
    if transaction.transaction_type == "EXPENSE":
        return -transaction.amount
    return Decimal("0")


def create_transaction(*, user, form):
    with db_transaction.atomic():
        transaction = form.save(commit=False)
        transaction.user = user
        transaction.save()
        _apply_balance(transaction)
    return transaction


def update_transaction(*, transaction, form):
    with db_transaction.atomic():
        old_transaction = Transaction.objects.select_related("account").get(
            pk=transaction.pk
        )
        _apply_balance(old_transaction, reverse=True)
        transaction = form.save()
        _apply_balance(transaction)
    return transaction


def delete_transaction(transaction):
    with db_transaction.atomic():
        _apply_balance(transaction, reverse=True)
        transaction.delete()


def _apply_balance(transaction, *, reverse=False):
    delta = _balance_delta(transaction)
    if reverse:
        delta = -delta

    account = transaction.account
    account.balance += delta
    account.save(update_fields=["balance", "updated_at"])
