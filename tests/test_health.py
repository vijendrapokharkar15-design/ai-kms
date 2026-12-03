"""Needs the database running: docker compose up -d"""


def test_health_reports_database_and_pgvector(client):
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["database"] == "connected", body
    assert body["pgvector"] == "installed", body
    assert body["status"] == "ok"
