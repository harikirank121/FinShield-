"""FastAPI integration tests covering Auth, RBAC, Ingestion, Alerts, Analytics, Models, Reports."""


def _login(client, email: str, password: str) -> str:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def test_rbac_and_full_api_workflow(client):
    admin_token = _login(client, "admin@finshield.io", "AdminPass123!")
    analyst_token = _login(client, "analyst@finshield.io", "AnalystPass123!")
    viewer_token = _login(client, "viewer@finshield.io", "ViewerPass123!")

    # Check baseline count from lifespan seed
    initial_overview = client.get("/api/v1/analytics/overview", headers={"Authorization": f"Bearer {viewer_token}"})
    assert initial_overview.status_code == 200
    initial_tx_count = initial_overview.json()["kpis"]["total_transactions"]

    # Viewer cannot mutate rules or generate datasets
    forbidden = client.post(
        "/api/v1/datasets/generate-synthetic",
        json={"name": "Blocked", "count": 50},
        headers={"Authorization": f"Bearer {viewer_token}"},
    )
    assert forbidden.status_code == 403

    # Analyst generates synthetic dataset
    gen_res = client.post(
        "/api/v1/datasets/generate-synthetic",
        json={"name": "API Test Batch", "count": 80, "fraud_rate": 0.15, "seed": 33, "inject_invalid_count": 1},
        headers={"Authorization": f"Bearer {analyst_token}"},
    )
    assert gen_res.status_code == 201
    assert gen_res.json()["records_processed"] == 80
    assert gen_res.json()["records_dlq"] == 1

    # Analyst ingests high-risk single transaction
    tx_res = client.post(
        "/api/v1/transactions/ingest",
        json={
            "transaction_id": "TX-API-TEST-999",
            "account_id": "ACCT-1005",
            "amount": 9500.0,
            "currency": "USD",
            "transaction_type": "WIRE",
            "channel": "api",
            "merchant_category": "crypto_exchange",
            "country": "NG",
            "home_country": "US",
            "device_id": "new_dev_888",
            "account_balance_before": 9800.0,
            "account_balance_after": 300.0,
        },
        headers={"Authorization": f"Bearer {analyst_token}"},
    )
    assert tx_res.status_code == 201
    assert tx_res.json()["risk_tier"] == "high"
    assert tx_res.json()["alert_created"] is True

    # Inspect transaction detail with explainability
    detail = client.get(
        "/api/v1/transactions/TX-API-TEST-999",
        headers={"Authorization": f"Bearer {viewer_token}"},
    )
    assert detail.status_code == 200
    body = detail.json()
    assert body["prediction"]["risk_score"] >= 70.0
    assert len(body["prediction"]["top_risk_factors"]) == 5

    # List alerts, update status, and add investigation note
    alerts = client.get("/api/v1/alerts", headers={"Authorization": f"Bearer {analyst_token}"}).json()
    assert alerts["total"] >= 1
    alert_id = alerts["items"][0]["id"]

    note_res = client.post(
        f"/api/v1/alerts/{alert_id}/notes",
        json={"note": "Verified new unrecognized device and cross-border wire.", "action_taken": "escalated"},
        headers={"Authorization": f"Bearer {analyst_token}"},
    )
    assert note_res.status_code == 201

    patch_res = client.patch(
        f"/api/v1/alerts/{alert_id}",
        json={"status": "confirmed_fraud", "analyst_feedback": "confirmed_fraud"},
        headers={"Authorization": f"Bearer {analyst_token}"},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["status"] == "confirmed_fraud"

    # Train ML model via API
    train_res = client.post(
        "/api/v1/models/train",
        json={"algorithm": "logistic_regression", "use_smote": True, "activate": True},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert train_res.status_code == 201
    assert train_res.json()["is_active"] is True

    # Overview analytics, CSV/JSON export, and pipeline health
    overview = client.get("/api/v1/analytics/overview", headers={"Authorization": f"Bearer {viewer_token}"})
    assert overview.status_code == 200
    assert overview.json()["kpis"]["total_transactions"] == initial_tx_count + 81

    csv_export = client.get("/api/v1/reports/export?format=csv", headers={"Authorization": f"Bearer {viewer_token}"})
    assert csv_export.status_code == 200
    assert "TX-API-TEST-999" in csv_export.text

    health = client.get("/api/v1/pipeline/health", headers={"Authorization": f"Bearer {viewer_token}"})
    assert health.status_code == 200
    assert health.json()["database_connected"] is True
    assert health.json()["dlq_summary"]["pending_retry"] >= 1
