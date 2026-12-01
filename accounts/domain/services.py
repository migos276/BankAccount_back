"""Couche de services métier (ENF-03 : logique séparée de l'interface).

Toutes les opérations :
  * valident leurs préconditions AVANT toute écriture (RG-07 / I3) ;
  * s'exécutent dans une transaction atomique (EF-07) ;
  * verrouillent les lignes concernées (select_for_update) pour éviter les
    courses entre opérations concurrentes ;
  * enregistrent une trace dans l'historique en cas de succès (RG-08).

Contrats (pré/postconditions), utiles pour la partie preuve de correction :

  deposit(a, m)
    pré  : a existe ∧ m > 0
    post : solde'(a) = solde(a) + m

  withdraw(a, m)
    pré  : a existe ∧ m > 0 ∧ m ≤ solde(a)
    post : solde'(a) = solde(a) − m ∧ solde'(a) ≥ 0

  transfer(s, d, m)
    pré  : s, d existent ∧ s ≠ d ∧ m > 0 ∧ m ≤ solde(s)
    post : solde'(s) = solde(s) − m ∧ solde'(d) = solde(d) + m
           ∧ solde'(s) + solde'(d) = solde(s) + solde(d)        (I2)
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from django.db import IntegrityError, transaction as db_transaction

from accounts.models import Account, Transaction, generate_account_number

from .exceptions import (
    AccountNotFoundError,
    InsufficientFundsError,
    InvalidAmountError,
    InvalidHolderError,
    InvalidInitialBalanceError,
    SameAccountTransferError,
)

TWO_PLACES = Decimal("0.01")
MAX_AMOUNT = Decimal("1000000000000")  # borne pédagogique : 10^12 FCFA


# --------------------------------------------------------------------------- #
# Validation des entrées
# --------------------------------------------------------------------------- #
def _to_decimal(value) -> Decimal:
    try:
        d = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise InvalidAmountError("Le montant doit être un nombre valide.")
    if not d.is_finite():
        raise InvalidAmountError("Le montant doit être un nombre valide.")
    if abs(d) > MAX_AMOUNT:
        raise InvalidAmountError("Le montant dépasse la limite autorisée (10^12).")
    return d.quantize(TWO_PLACES)


def _to_id(value) -> int:
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        raise AccountNotFoundError()


def validate_positive_amount(value) -> Decimal:
    """RG-02."""
    amount = _to_decimal(value)
    if amount <= 0:
        raise InvalidAmountError()
    return amount


# --------------------------------------------------------------------------- #
# Résultat d'un transfert
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class TransferResult:
    reference: str
    source: Account
    destination: Account
    amount: Decimal


# --------------------------------------------------------------------------- #
# Service
# --------------------------------------------------------------------------- #
class BankService:
    """Point d'entrée unique de la logique métier."""

    # -- Lecture -------------------------------------------------------------
    @staticmethod
    def get_account(account_id) -> Account:
        try:
            return Account.objects.get(pk=account_id)
        except (Account.DoesNotExist, ValueError, TypeError):
            raise AccountNotFoundError()

    @staticmethod
    def list_accounts():
        return Account.objects.all()

    @staticmethod
    def history(account_id, order: str = "desc"):
        """UC-06 : historique dans l'ordre choisi ('asc' ou 'desc')."""
        account = BankService.get_account(account_id)
        qs = account.transactions.select_related("counterparty")
        if order == "asc":
            return qs.order_by("created_at", "id")
        return qs.order_by("-created_at", "-id")

    # -- Création ------------------------------------------------------------
    @staticmethod
    def create_account(holder: str, initial_balance=0) -> Account:
        """UC-01 / EF-01 / EF-02."""
        holder = (holder or "").strip()
        if not holder:
            raise InvalidHolderError()
        if len(holder) > 120:
            raise InvalidHolderError("Le nom du titulaire ne doit pas dépasser 120 caractères.")

        try:
            balance = _to_decimal(initial_balance)
        except InvalidAmountError:
            raise InvalidInitialBalanceError("Le solde initial doit être un nombre valide.")
        if balance < 0:
            raise InvalidInitialBalanceError()

        # I4 : unicité garantie par contrainte DB ; on réessaie en cas de collision.
        for _ in range(5):
            try:
                with db_transaction.atomic():
                    account = Account.objects.create(
                        number=generate_account_number(), holder=holder, balance=balance
                    )
                    Transaction.objects.create(
                        account=account,
                        kind=Transaction.Kind.OPENING,
                        amount=balance,
                        balance_after=balance,
                    )
                    return account
            except IntegrityError:
                continue
        raise RuntimeError("Impossible de générer un numéro de compte unique.")

    # -- Opérations ----------------------------------------------------------
    @staticmethod
    def _lock(account_id) -> Account:
        try:
            return Account.objects.select_for_update().get(pk=account_id)
        except (Account.DoesNotExist, ValueError, TypeError):
            raise AccountNotFoundError()

    @staticmethod
    def deposit(account_id, amount) -> Transaction:
        """UC-03 / EF-04."""
        amount = validate_positive_amount(amount)
        with db_transaction.atomic():
            account = BankService._lock(account_id)
            account.balance += amount
            account.save(update_fields=["balance"])
            return Transaction.objects.create(
                account=account,
                kind=Transaction.Kind.DEPOSIT,
                amount=amount,
                balance_after=account.balance,
            )

    @staticmethod
    def withdraw(account_id, amount) -> Transaction:
        """UC-04 / EF-05."""
        amount = validate_positive_amount(amount)
        with db_transaction.atomic():
            account = BankService._lock(account_id)
            if amount > account.balance:
                raise InsufficientFundsError()
            account.balance -= amount
            account.save(update_fields=["balance"])
            return Transaction.objects.create(
                account=account,
                kind=Transaction.Kind.WITHDRAWAL,
                amount=amount,
                balance_after=account.balance,
            )

    @staticmethod
    def transfer(source_id, destination_id, amount) -> TransferResult:
        """UC-05 / EF-06 / EF-07 : transfert atomique."""
        amount = validate_positive_amount(amount)
        source_id = _to_id(source_id)
        destination_id = _to_id(destination_id)
        if source_id == destination_id:
            raise SameAccountTransferError()

        with db_transaction.atomic():
            # Verrouillage dans un ordre déterministe pour éviter les interblocages.
            locked = {i: BankService._lock(i) for i in sorted([source_id, destination_id])}
            source = locked[source_id]
            destination = locked[destination_id]

            if amount > source.balance:
                raise InsufficientFundsError()

            source.balance -= amount
            destination.balance += amount
            source.save(update_fields=["balance"])
            destination.save(update_fields=["balance"])

            reference = "TR" + secrets.token_hex(6).upper()
            Transaction.objects.create(
                account=source,
                kind=Transaction.Kind.TRANSFER_OUT,
                amount=amount,
                balance_after=source.balance,
                counterparty=destination,
                reference=reference,
            )
            Transaction.objects.create(
                account=destination,
                kind=Transaction.Kind.TRANSFER_IN,
                amount=amount,
                balance_after=destination.balance,
                counterparty=source,
                reference=reference,
            )
            return TransferResult(reference, source, destination, amount)
