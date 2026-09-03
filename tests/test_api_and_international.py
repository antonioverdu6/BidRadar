import pytest
from fastapi.testclient import TestClient
from src.api.server import app
from src.ingestion.connectors.international_connectors import ZollClient, EncheresPubliquesClient, GovDealsClient

client = TestClient(app)

def test_api_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"

def test_api_stats():
    response = client.get("/api/v1/stats")
    assert response.status_code == 200
    data = response.json()
    assert "total" in data

def test_api_top_opportunities():
    response = client.get("/api/v1/opportunities/top?limit=5")
    assert response.status_code == 200
    assert isinstance(response.json(), list)

def test_international_connectors_init():
    zoll = ZollClient()
    assert zoll.portal_id == "zoll_de"
    assert zoll.country_code == "DE"

    encheres = EncheresPubliquesClient()
    assert encheres.portal_id == "encheres_fr"
    assert encheres.country_code == "FR"

    govdeals = GovDealsClient()
    assert govdeals.portal_id == "govdeals_us"
    assert govdeals.country_code == "US"
