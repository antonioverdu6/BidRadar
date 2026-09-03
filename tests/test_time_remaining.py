import pytest
from datetime import datetime, timedelta
from src.alerts.alert_engine import AlertEngine

def test_format_time_remaining_none():
    res = AlertEngine.format_time_remaining(None)
    assert "Fecha no especificada" in res

def test_format_time_remaining_past():
    past = datetime.now() - timedelta(days=2)
    res = AlertEngine.format_time_remaining(past)
    assert "Subasta finalizada" in res

def test_format_time_remaining_future():
    future = datetime.now() + timedelta(days=3, hours=5)
    res = AlertEngine.format_time_remaining(future)
    assert "Quedan 3d" in res
