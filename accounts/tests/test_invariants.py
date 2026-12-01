"""Tests d'intégration et de propriétés (invariants I1–I4).

Une séquence pseudo-aléatoire reproductible (graine fixe, ENF-05)
d'opérations valides et invalides est appliquée ; après chaque pas on vérifie :
  I1  tous les soldes ≥ 0
  I2  la somme globale n'évolue que par dépôts/retraits (conservation par transfert)
  I3  une opération rejetée ne modifie aucun solde
  +   cohérence solde ↔ historique (solde = balance_after de la dernière écriture)
"""

import random
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.test import TestCase

from accounts.domain.exceptions import DomainError
from accounts.domain.services import BankService
from accounts.models import Account


def snapshot():
    return {a.pk: a.balance for a in Account.objects.all()}


class InvariantPropertyTests(TestCase):
    SEED = 4027
    STEPS = 400

    def test_random_operation_sequence_preserves_invariants(self):
        rng = random.Random(self.SEED)
        ids = [BankService.create_account(f"C{i}", rng.randint(0, 50_000)).pk for i in range(5)]
        expected_total = sum(snapshot().values())

        for _ in range(self.STEPS):
            op = rng.choice(["deposit", "withdraw", "transfer"])
            amount = rng.choice([-100, 0, rng.randint(1, 80_000)])
            src, dst = rng.choice(ids), rng.choice(ids)
            before = snapshot()
            try:
                if op == "deposit":
                    BankService.deposit(src, amount)
                    expected_total += Decimal(amount)
                elif op == "withdraw":
                    BankService.withdraw(src, amount)
                    expected_total -= Decimal(amount)
                else:
                    BankService.transfer(src, dst, amount)
                    after = snapshot()
                    # I2
                    self.assertEqual(before[src] + before[dst], after[src] + after[dst])
            except DomainError:
                # I3
                self.assertEqual(before, snapshot())

            current = snapshot()
            # I1
            self.assertTrue(all(b >= 0 for b in current.values()), current)
            self.assertEqual(sum(current.values()), expected_total)

        # Cohérence solde ↔ historique
        for acc in Account.objects.all():
            last = BankService.history(acc.pk).first()
            self.assertEqual(last.balance_after, acc.balance)


class DatabaseGuardTests(TestCase):
    def test_db_rejects_negative_balance(self):
        """I1 garanti aussi par contrainte SQL (défense en profondeur)."""
        acc = BankService.create_account("X", 10)
        acc.balance = Decimal("-1")
        with self.assertRaises(IntegrityError), transaction.atomic():
            acc.save()
