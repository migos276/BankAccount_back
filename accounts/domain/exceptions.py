"""Exceptions métier.

Chaque refus d'opération est représenté par une exception typée portant un
code stable (utile pour les tests et pour l'interface) et un message lisible
(EF-10 : résultat explicite, succès ou motif du refus).
"""


class DomainError(Exception):
    """Erreur métier générique : l'opération est refusée, aucun solde n'est modifié."""

    code = "domain_error"
    http_status = 400

    def __init__(self, message: str | None = None):
        self.message = message or self.default_message()
        super().__init__(self.message)

    def default_message(self) -> str:
        return "Opération refusée."


class InvalidAmountError(DomainError):
    """RG-02 : tout montant doit être strictement positif."""

    code = "invalid_amount"

    def default_message(self) -> str:
        return "Le montant doit être strictement positif."


class InvalidInitialBalanceError(DomainError):
    """EF-02 : le solde initial doit être supérieur ou égal à zéro."""

    code = "invalid_initial_balance"

    def default_message(self) -> str:
        return "Le solde initial doit être supérieur ou égal à zéro."


class InvalidHolderError(DomainError):
    code = "invalid_holder"

    def default_message(self) -> str:
        return "Le nom du titulaire est obligatoire."


class InsufficientFundsError(DomainError):
    """RG-03 / RG-01 : un retrait ne peut pas dépasser le solde disponible."""

    code = "insufficient_funds"
    http_status = 409

    def default_message(self) -> str:
        return "Solde insuffisant pour effectuer cette opération."


class AccountNotFoundError(DomainError):
    """RG-04 : un compte doit exister avant toute opération qui le concerne."""

    code = "account_not_found"
    http_status = 404

    def default_message(self) -> str:
        return "Compte introuvable."


class SameAccountTransferError(DomainError):
    """RG-05 : comptes source et destinataire distincts."""

    code = "same_account"

    def default_message(self) -> str:
        return "Le compte source et le compte destinataire doivent être différents."
