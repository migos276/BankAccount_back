"""Sérialiseurs : traduction JSON <-> objets. Aucune règle métier ici."""

from rest_framework import serializers

from accounts.models import Account, Transaction


class AccountSerializer(serializers.ModelSerializer):
    class Meta:
        model = Account
        fields = ["id", "number", "holder", "balance", "created_at"]


class AccountRefSerializer(serializers.ModelSerializer):
    class Meta:
        model = Account
        fields = ["id", "number", "holder"]


class TransactionSerializer(serializers.ModelSerializer):
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)
    counterparty = AccountRefSerializer(read_only=True)
    account = AccountRefSerializer(read_only=True)

    class Meta:
        model = Transaction
        fields = [
            "id", "account", "kind", "kind_label", "amount", "balance_after",
            "counterparty", "reference", "created_at",
        ]


# Entrées : on accepte des valeurs brutes, la validation métier est faite par le service.
class CreateAccountInput(serializers.Serializer):
    holder = serializers.CharField(allow_blank=True, required=False, default="")
    initial_balance = serializers.CharField(required=False, default="0")


class AmountInput(serializers.Serializer):
    amount = serializers.CharField()


class TransferInput(serializers.Serializer):
    source = serializers.CharField()
    destination = serializers.CharField()
    amount = serializers.CharField()
