"""Couche de présentation (API REST). Délègue toute décision au BankService."""

from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from accounts.domain.services import BankService
from accounts.models import Transaction

from .serializers import (
    AccountSerializer,
    AmountInput,
    CreateAccountInput,
    TransactionSerializer,
    TransferInput,
)


def _validated(serializer_cls, data):
    s = serializer_cls(data=data)
    s.is_valid(raise_exception=True)
    return s.validated_data


@api_view(["GET", "POST"])
def accounts(request):
    if request.method == "GET":
        return Response(AccountSerializer(BankService.list_accounts(), many=True).data)
    data = _validated(CreateAccountInput, request.data)
    account = BankService.create_account(data["holder"], data["initial_balance"])
    return Response(AccountSerializer(account).data, status=status.HTTP_201_CREATED)


@api_view(["GET"])
def account_detail(request, pk):
    return Response(AccountSerializer(BankService.get_account(pk)).data)


@api_view(["POST"])
def deposit(request, pk):
    data = _validated(AmountInput, request.data)
    tx = BankService.deposit(pk, data["amount"])
    return Response(
        {"message": "Dépôt effectué.", "transaction": TransactionSerializer(tx).data,
         "account": AccountSerializer(tx.account).data},
        status=status.HTTP_201_CREATED,
    )


@api_view(["POST"])
def withdraw(request, pk):
    data = _validated(AmountInput, request.data)
    tx = BankService.withdraw(pk, data["amount"])
    return Response(
        {"message": "Retrait effectué.", "transaction": TransactionSerializer(tx).data,
         "account": AccountSerializer(tx.account).data},
        status=status.HTTP_201_CREATED,
    )


@api_view(["GET"])
def account_transactions(request, pk):
    order = request.query_params.get("order", "desc")
    qs = BankService.history(pk, "asc" if order == "asc" else "desc")
    return Response(TransactionSerializer(qs, many=True).data)


@api_view(["POST"])
def transfer(request):
    data = _validated(TransferInput, request.data)
    result = BankService.transfer(data["source"], data["destination"], data["amount"])
    return Response(
        {
            "message": "Transfert effectué.",
            "reference": result.reference,
            "amount": str(result.amount),
            "source": AccountSerializer(result.source).data,
            "destination": AccountSerializer(result.destination).data,
        },
        status=status.HTTP_201_CREATED,
    )


@api_view(["GET"])
def recent_transactions(request):
    qs = Transaction.objects.select_related("account", "counterparty").order_by("-created_at", "-id")[:20]
    return Response(TransactionSerializer(qs, many=True).data)
