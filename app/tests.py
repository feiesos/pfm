from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import Client, SimpleTestCase, TestCase, override_settings

from .services.agent_service import (
	AgentServiceError,
	available_models,
	run_agent,
	stream_agent,
)
from .forms import TransactionForm
from .models import Account, Category, Transaction
from .services.transaction_service import (
	create_transaction,
	delete_transaction,
	update_transaction,
)


class AgentServiceTests(SimpleTestCase):
	@override_settings(
		AI_API_KEY="test-key",
		AI_MODEL="model-a",
		AI_MODELS=("model-a",),
		AI_BASE_URL="https://api.example.com/v1",
	)
	def test_agent_model_has_streaming_enabled(self):
		with patch("app.services.agent_service.ChatOpenAI") as chat_model:
			with patch("app.services.agent_service.create_agent"):
				from .services.agent_service import _build_agent

				_build_agent()

		self.assertTrue(chat_model.call_args.kwargs["streaming"])

	async def test_stream_agent_emits_tokens_and_done_event(self):
		class MessageChunk:
			type = "AIMessageChunk"
			content = "流式内容"

		class FakeAgent:
			async def astream(self, *args, **kwargs):
				yield MessageChunk(), {}

		with patch("app.services.agent_service._build_agent", return_value=FakeAgent()):
			events = [
				event
				async for event in stream_agent(
					user_id=1,
					message="测试",
					history=[],
					model_name="model-a",
				)
			]

		self.assertEqual(events[0], {"token": "流式内容"})
		self.assertTrue(events[-1]["done"])
		self.assertEqual(events[-1]["history"], ["测试", "流式内容"])

	def test_tool_call_schema_hides_runtime_context(self):
		from .services.agent_service import (
			account_summary,
			budget_status,
			goal_status,
			spending_summary,
		)

		tools = [account_summary, spending_summary, budget_status, goal_status]
		visible_fields = [
			field
			for tool in tools
			for field in tool.tool_call_schema.model_fields
		]

		self.assertNotIn("runtime", visible_fields)
		self.assertIn("days", visible_fields)

	@override_settings(AI_API_KEY="")
	def test_agent_requires_api_key_before_request(self):
		with self.assertRaises(AgentServiceError):
			run_agent(user_id=1, message="查看余额", history=[])

	@override_settings(AI_API_KEY="test-key", AI_MODEL="")
	def test_agent_requires_model_before_request(self):
		with self.assertRaises(AgentServiceError):
			run_agent(user_id=1, message="查看余额", history=[])

	@override_settings(AI_MODELS=("model-a", "model-b"))
	def test_available_models_comes_from_allowlist(self):
		self.assertEqual(available_models(), ("model-a", "model-b"))

	@override_settings(
		AI_API_KEY="test-key",
		AI_MODEL="model-a",
		AI_MODELS=("model-a", "model-b"),
	)
	def test_unlisted_model_is_rejected(self):
		with self.assertRaises(AgentServiceError):
			run_agent(
				user_id=1,
				message="查看余额",
				history=[],
				model_name="unlisted-model",
			)


class ModelSelectionViewTests(TestCase):
	@override_settings(AI_MODELS=("model-a", "model-b"))
	def test_model_selection_is_saved_in_session(self):
		user = User.objects.create_user(username="model-user", password="secret")
		client = Client()
		client.force_login(user)

		response = client.post(
			"/ai-assistant/",
			{"action": "select_model", "model": "model-b"},
			HTTP_HOST="localhost",
		)

		self.assertEqual(response.status_code, 200)
		self.assertEqual(response.json()["selected_model"], "model-b")
		self.assertEqual(client.session["ai_model"], "model-b")

	@override_settings(AI_MODELS=("model-a", "model-b"))
	def test_unlisted_model_selection_is_rejected(self):
		user = User.objects.create_user(username="invalid-model-user", password="secret")
		client = Client()
		client.force_login(user)

		response = client.post(
			"/ai-assistant/",
			{"action": "select_model", "model": "unlisted-model"},
			HTTP_HOST="localhost",
		)

		self.assertEqual(response.status_code, 400)


class TransactionServiceTests(TestCase):
	def setUp(self):
		self.user = User.objects.create_user(username="tester", password="secret")
		self.first_account = Account.objects.create(
			user=self.user,
			name="现金",
			account_type="CASH",
			balance=Decimal("100.00"),
		)
		self.second_account = Account.objects.create(
			user=self.user,
			name="银行卡",
			account_type="BANK",
			balance=Decimal("200.00"),
		)
		self.category = Category.objects.create(
			user=self.user,
			name="餐饮",
			category_type="EXPENSE",
		)

	def test_create_transaction_updates_account_balance(self):
		form = TransactionForm(
			{
				"account": self.first_account.pk,
				"category": self.category.pk,
				"amount": "25.50",
				"transaction_type": "EXPENSE",
				"description": "午餐",
				"date": "2026-09-04",
			},
			user=self.user,
		)

		self.assertTrue(form.is_valid())
		create_transaction(user=self.user, form=form)

		self.first_account.refresh_from_db()
		self.assertEqual(self.first_account.balance, Decimal("74.50"))

	def test_update_transaction_rebalances_both_accounts(self):
		transaction = Transaction.objects.create(
			user=self.user,
			account=self.first_account,
			category=self.category,
			amount=Decimal("25.00"),
			transaction_type="EXPENSE",
			date="2026-09-04",
		)
		self.first_account.balance -= transaction.amount
		self.first_account.save(update_fields=["balance"])

		form = TransactionForm(
			{
				"account": self.second_account.pk,
				"category": self.category.pk,
				"amount": "40.00",
				"transaction_type": "INCOME",
				"description": "退款",
				"date": "2026-09-04",
			},
			instance=transaction,
			user=self.user,
		)

		self.assertTrue(form.is_valid())
		update_transaction(transaction=transaction, form=form)

		self.first_account.refresh_from_db()
		self.second_account.refresh_from_db()
		self.assertEqual(self.first_account.balance, Decimal("100.00"))
		self.assertEqual(self.second_account.balance, Decimal("240.00"))

	def test_delete_transaction_reverts_account_balance(self):
		transaction = Transaction.objects.create(
			user=self.user,
			account=self.first_account,
			category=self.category,
			amount=Decimal("25.00"),
			transaction_type="EXPENSE",
			date="2026-09-04",
		)
		self.first_account.balance -= transaction.amount
		self.first_account.save(update_fields=["balance"])

		delete_transaction(transaction)

		self.first_account.refresh_from_db()
		self.assertEqual(self.first_account.balance, Decimal("100.00"))
		self.assertFalse(Transaction.objects.filter(pk=transaction.pk).exists())

# Create your tests here.
