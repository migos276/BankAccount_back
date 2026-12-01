"""Tests fonctionnels de l'API REST (scénarios de bout en bout)."""

from rest_framework.test import APITestCase


class ApiScenarioTests(APITestCase):
    def create(self, holder, balance):
        r = self.client.post("/api/accounts/", {"holder": holder, "initial_balance": balance}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        return r.data

    def test_full_scenario_from_specification(self):
        """§5.2 : A=100 000, B=50 000, transfert 30 000 puis 120 000."""
        a = self.create("A", "100000")
        b = self.create("B", "50000")

        r = self.client.post("/api/transfers/", {"source": a["id"], "destination": b["id"], "amount": "30000"}, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.data["source"]["balance"], "70000.00")
        self.assertEqual(r.data["destination"]["balance"], "80000.00")

        r = self.client.post("/api/transfers/", {"source": a["id"], "destination": b["id"], "amount": "120000"}, format="json")
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.data["error"]["code"], "insufficient_funds")

        self.assertEqual(self.client.get(f"/api/accounts/{a['id']}/").data["balance"], "70000.00")
        self.assertEqual(self.client.get(f"/api/accounts/{b['id']}/").data["balance"], "80000.00")

    def test_negative_initial_balance(self):
        r = self.client.post("/api/accounts/", {"holder": "X", "initial_balance": "-5"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.data["error"]["code"], "invalid_initial_balance")

    def test_deposit_withdraw_and_history(self):
        a = self.create("A", "50000")
        r = self.client.post(f"/api/accounts/{a['id']}/deposit/", {"amount": "20000"}, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.data["account"]["balance"], "70000.00")

        r = self.client.post(f"/api/accounts/{a['id']}/withdraw/", {"amount": "0"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.data["error"]["code"], "invalid_amount")

        h = self.client.get(f"/api/accounts/{a['id']}/transactions/?order=asc").data
        self.assertEqual([t["kind"] for t in h], ["OPENING", "DEPOSIT"])

    def test_unknown_account(self):
        r = self.client.get("/api/accounts/9999/")
        self.assertEqual(r.status_code, 404)
        self.assertEqual(r.data["error"]["code"], "account_not_found")

    def test_self_transfer(self):
        a = self.create("A", "100")
        r = self.client.post("/api/transfers/", {"source": a["id"], "destination": a["id"], "amount": "10"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.data["error"]["code"], "same_account")

    def test_missing_fields(self):
        r = self.client.post("/api/transfers/", {}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.data["error"]["code"], "invalid_input")
