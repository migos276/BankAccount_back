"""Format d'erreur uniforme (EF-10) : {"error": {"code": ..., "message": ...}}."""

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_handler

from accounts.domain.exceptions import DomainError


def exception_handler(exc, context):
    if isinstance(exc, DomainError):
        return Response(
            {"error": {"code": exc.code, "message": exc.message}}, status=exc.http_status
        )
    response = drf_handler(exc, context)
    if response is not None and response.status_code == status.HTTP_400_BAD_REQUEST:
        response.data = {
            "error": {"code": "invalid_input", "message": "Données invalides.", "details": response.data}
        }
    return response
