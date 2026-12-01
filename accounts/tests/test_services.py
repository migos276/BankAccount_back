"""Tests unitaires du service métier – scénarios de référence T-01 à T-10.

Chaque test indique l'exigence (EF), la règle (RG) ou l'invariant (I) couvert
afin d'assurer la traçabilité (ENF-04).
"""

from decimal import Decimal

from django.test import TestCase

from accounts.domain.exceptions import (
    AccountNotFoundError,
    InsufficientFundsError,
    InvalidAmountError,
    InvalidHolderError,
    InvalidInitialBalanceError,
    SameAccountTransferError,
)
from accounts.domain.services import BankService
from accounts.models import Account, Transaction

D = Decimal


def balance(account) -> Decimal:
    return Account.objects.get(pk=account.pk).balance


class CreateAccountTests(TestCase):
    def test_T01_create_with_zero_balance(self):
        """T-01 | EF-01, EF-02"""
        acc = BankService.create_account("Alice", 0)
        self.assertEqual(balance(acc), D("0"))
        self.assertTrue(acc.number.startswith("BA"))

    def test_T02_create_with_negative_balance_is_refused(self):
        """T-02 | EF-02, RG-01"""
        with self.assertRaises(InvalidInitialBalanceError):
            BankService.create_account("Bob", -1)
        self.assertEqual(Account.objects.count(), 0)

    def test_create_requires_holder(self):
        with self.assertRaises(InvalidHolderError):
            BankService.create_account("   ", 100)

    def test_create_rejects_non_numeric_balance(self):
        with self.assertRaises(InvalidInitialBalanceError):
            BankService.create_account("Eve", "abc")

    def test_I4_account_numbers_are_unique(self):
        """I4 | EF-01"""
        numbers = {BankService.create_account(f"U{i}", 0).number for i in range(50)}
        self.assertEqual(len(numbers), 50)

    def test_opening_is_recorded(self):
        """RG-08"""
        acc = BankService.create_account("Alice", 5000)
        tx = acc.transactions.get()
        self.assertEqual(tx.kind, Transaction.Kind.OPENING)
        self.assertEqual(tx.amount, D("5000"))


class DepositTests(TestCase):
    def setUp(self):
        self.acc = BankService.create_account("Alice", 50_000)

    def test_T03_valid_deposit(self):
        """T-03 | EF-04, UC-03"""
        BankService.deposit(self.acc.pk, 20_000)
        self.assertEqual(balance(self.acc), D("70000"))

    def test_T04_zero_or_negative_deposit_is_refused(self):
        """T-04 | EF-04, RG-02, RG-07, I3"""
        for bad in (0, -1, "-500", "abc", None, "NaN", "Infinity"):
            with self.subTest(amount=bad):
                with self.assertRaises(InvalidAmountError):
                    BankService.deposit(self.acc.pk, bad)
                self.assertEqual(balance(self.acc), D("50000"))

    def test_deposit_on_unknown_account(self):
        """RG-04"""
        with self.assertRaises(AccountNotFoundError):
            BankService.deposit(99999, 100)


class WithdrawTests(TestCase):
    def setUp(self):
        self.acc = BankService.create_account("Alice", 100_000)

    def test_T05_valid_withdrawal(self):
        """T-05 | EF-05, UC-04"""
        BankService.withdraw(self.acc.pk, 30_000)
        self.assertEqual(balance(self.acc), D("70000"))

    def test_withdraw_exactly_balance(self):
        """Valeur limite : retrait égal au solde -> solde 0 (I1)."""
        BankService.withdraw(self.acc.pk, 100_000)
        self.assertEqual(balance(self.acc), D("0"))

    def test_T06_withdraw_more_than_balance_is_refused(self):
        """T-06 | EF-05, RG-03, RG-07, I1, I3"""
        with self.assertRaises(InsufficientFundsError):
            BankService.withdraw(self.acc.pk, 120_000)
        self.assertEqual(balance(self.acc), D("100000"))

    def test_withdraw_invalid_amount(self):
        for bad in (0, -10):
            with self.subTest(amount=bad), self.assertRaises(InvalidAmountError):
                BankService.withdraw(self.acc.pk, bad)
        self.assertEqual(balance(self.acc), D("100000"))

    def test_refused_withdrawal_is_not_in_history(self):
        """RG-07 / RG-08 : une opération refusée ne laisse pas de trace."""
        with self.assertRaises(InsufficientFundsError):
            BankService.withdraw(self.acc.pk, 1_000_000)
        self.assertEqual(self.acc.transactions.count(), 1)  # ouverture seulement


class TransferTests(TestCase):
    def setUp(self):
        self.a = BankService.create_account("A", 100_000)
        self.b = BankService.create_account("B", 50_000)

    def test_T07_valid_transfer(self):
        """T-07 | EF-06, EF-07, RG-06, I2"""
        BankService.transfer(self.a.pk, self.b.pk, 30_000)
        self.assertEqual(balance(self.a), D("70000"))
        self.assertEqual(balance(self.b), D("80000"))
        self.assertEqual(balance(self.a) + balance(self.b), D("150000"))

    def test_T08_transfer_above_balance_is_refused(self):
        """T-08 | EF-07, EF-09, I3"""
        with self.assertRaises(InsufficientFundsError):
            BankService.transfer(self.a.pk, self.b.pk, 120_000)
        self.assertEqual(balance(self.a), D("100000"))
        self.assertEqual(balance(self.b), D("50000"))

    def test_T09_transfer_to_self_is_refused(self):
        """T-09 | EF-06, RG-05"""
        with self.assertRaises(SameAccountTransferError):
            BankService.transfer(self.a.pk, self.a.pk, 10)
        with self.assertRaises(SameAccountTransferError):
            BankService.transfer(str(self.a.pk), f" {self.a.pk}", 10)
        self.assertEqual(balance(self.a), D("100000"))

    def test_transfer_to_unknown_account(self):
        """RG-04 + atomicité : la source n'est pas débitée."""
        with self.assertRaises(AccountNotFoundError):
            BankService.transfer(self.a.pk, 99999, 10)
        self.assertEqual(balance(self.a), D("100000"))

    def test_transfer_invalid_amount(self):
        with self.assertRaises(InvalidAmountError):
            BankService.transfer(self.a.pk, self.b.pk, 0)

    def test_transfer_creates_two_linked_entries(self):
        """RG-08"""
        result = BankService.transfer(self.a.pk, self.b.pk, 1_000)
        entries = Transaction.objects.filter(reference=result.reference)
        self.assertEqual(entries.count(), 2)
        self.assertSetEqual(
            set(entries.values_list("kind", flat=True)),
            {Transaction.Kind.TRANSFER_OUT, Transaction.Kind.TRANSFER_IN},
        )


class HistoryTests(TestCase):
    def test_T10_history_after_accepted_operation(self):
        """T-10 | EF-08, UC-06"""
        acc = BankService.create_account("Alice", 10_000)
        BankService.deposit(acc.pk, 2_500)
        last = BankService.history(acc.pk).first()
        self.assertEqual(last.kind, Transaction.Kind.DEPOSIT)
        self.assertEqual(last.amount, D("2500"))
        self.assertEqual(last.balance_after, D("12500"))

    def test_history_order(self):
        """UC-06 : ordre choisi."""
        acc = BankService.create_account("Alice", 0)
        BankService.deposit(acc.pk, 1)
        BankService.deposit(acc.pk, 2)
        asc = [t.amount for t in BankService.history(acc.pk, "asc")]
        desc = [t.amount for t in BankService.history(acc.pk, "desc")]
        self.assertEqual(asc, [D("0"), D("1"), D("2")])
        self.assertEqual(desc, list(reversed(asc)))
