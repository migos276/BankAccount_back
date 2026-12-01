from django.urls import path

from . import views

urlpatterns = [
    path("accounts/", views.accounts, name="accounts"),
    path("accounts/<int:pk>/", views.account_detail, name="account-detail"),
    path("accounts/<int:pk>/deposit/", views.deposit, name="account-deposit"),
    path("accounts/<int:pk>/withdraw/", views.withdraw, name="account-withdraw"),
    path("accounts/<int:pk>/transactions/", views.account_transactions, name="account-transactions"),
    path("transfers/", views.transfer, name="transfer"),
    path("transactions/", views.recent_transactions, name="transactions"),
]
