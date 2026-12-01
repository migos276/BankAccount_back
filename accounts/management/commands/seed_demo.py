"""Crée les comptes fictifs du scénario §5.2 : A = 100 000 FCFA, B = 50 000 FCFA."""

from django.core.management.base import BaseCommand

from accounts.domain.services import BankService


class Command(BaseCommand):
    help = "Insère des comptes de démonstration (données fictives)."

    def handle(self, *args, **options):
        for holder, balance in [("Compte A – Awa Ndongo", 100_000), ("Compte B – Jean Mbarga", 50_000)]:
            acc = BankService.create_account(holder, balance)
            self.stdout.write(self.style.SUCCESS(f"{acc.number}  {holder}  {balance} FCFA"))
