"""Couche de persistance : comptes et transactions.

Les invariants critiques sont aussi garantis au niveau de la base de données
(défense en profondeur) :
  - I1 : CheckConstraint balance >= 0
  - I4 : numéro de compte unique
"""

import secrets

from django.db import models


def generate_account_number() -> str:
    return "BA" + "".join(secrets.choice("0123456789") for _ in range(10))


class Account(models.Model):
    number = models.CharField("numéro", max_length=12, unique=True, editable=False)
    holder = models.CharField("titulaire", max_length=120)
    balance = models.DecimalField("solde", max_digits=15, decimal_places=2, default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(balance__gte=0), name="account_balance_non_negative"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.number} – {self.holder}"


class Transaction(models.Model):
    class Kind(models.TextChoices):
        OPENING = "OPENING", "Ouverture"
        DEPOSIT = "DEPOSIT", "Dépôt"
        WITHDRAWAL = "WITHDRAWAL", "Retrait"
        TRANSFER_OUT = "TRANSFER_OUT", "Transfert émis"
        TRANSFER_IN = "TRANSFER_IN", "Transfert reçu"

    account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="transactions")
    kind = models.CharField(max_length=16, choices=Kind.choices)
    amount = models.DecimalField(max_digits=15, decimal_places=2)
    balance_after = models.DecimalField(max_digits=15, decimal_places=2)
    counterparty = models.ForeignKey(
        Account, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    reference = models.CharField(max_length=32, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.CheckConstraint(condition=models.Q(amount__gte=0), name="transaction_amount_non_negative"),
        ]

    def __str__(self) -> str:
        return f"{self.kind} {self.amount} ({self.account.number})"
