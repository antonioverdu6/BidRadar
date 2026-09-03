import pytest
from datetime import datetime
from src.ingestion.connectors.escrapalia_parser import EscrapaliaParser

def test_escrapalia_parser_tangible_filter():
    tangible_batch = {
        "id": "123",
        "estate": False,
        "categoryHash": "maquinaria-industrial",
        "categoryName": "Maquinaria Industrial"
    }
    assert EscrapaliaParser.is_tangible_movable_lot(tangible_batch) is True

    real_estate_batch = {
        "id": "456",
        "estate": True,
        "categoryHash": "inmuebles",
        "categoryName": "Inmuebles"
    }
    assert EscrapaliaParser.is_tangible_movable_lot(real_estate_batch) is False

    vehicle_batch = {
        "id": "789",
        "estate": False,
        "categoryHash": "coches-segunda-mano",
        "categoryName": "Vehículos"
    }
    assert EscrapaliaParser.is_tangible_movable_lot(vehicle_batch) is True

def test_escrapalia_parser_batch_summary():
    raw_summary = {
        "id": "test-batch-001",
        "hash": "lote-taburete-vigar",
        "name": "1 Taburete Vigar",
        "categoryName": "Mobiliario",
        "endDate": "2026-08-10T18:00:00+00:00",
        "lastBid": 50.0,
        "isAuctionActive": True
    }
    parsed = EscrapaliaParser.parse_batch_summary(raw_summary)
    assert parsed["auction_id"] == "ESCRAPALIA-test-batch-001"
    assert parsed["hash"] == "lote-taburete-vigar"
    assert parsed["url"] == "https://www.escrapalia.com/es/lote/lote-taburete-vigar"
    assert isinstance(parsed["end_date"], datetime)
    assert parsed["current_price"] == 50.0

def test_escrapalia_parser_batch_detail():
    raw_detail = {
        "id": "detail-001",
        "hash": "compresor-industrial-50l",
        "name": "Compresor Industrial 50L",
        "description": "Compresor de aire en excelente estado",
        "specifications": "50L capacity, 230V",
        "appraisedValue": 450.0,
        "initialBid": 100.0,
        "depositValue": 20.0,
        "isAuctionActive": True,
        "startDate": "2026-07-01T10:00:00+00:00",
        "endDate": "2026-08-15T10:00:00+00:00",
        "location": {"city": "Madrid", "province": "Madrid"}
    }
    parsed = EscrapaliaParser.parse_batch_detail(raw_detail)
    assert parsed["auction_id"] == "ESCRAPALIA-detail-001"
    assert parsed["valuation_amount"] == 450.0
    assert parsed["minimum_bid"] == 100.0
    assert parsed["deposit_amount"] == 20.0
    assert "Compresor Industrial 50L" in parsed["raw_description"]
    assert "Compresor de aire en excelente estado" in parsed["raw_description"]
    assert "50L capacity, 230V" in parsed["raw_description"]
