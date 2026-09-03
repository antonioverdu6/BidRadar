import pytest
from unittest.mock import patch, MagicMock
from src.alerts.alert_engine import AlertEngine

@pytest.mark.anyio
async def test_send_daily_summary():
    alert_engine = AlertEngine()
    alert_engine.bot_token = "fake_token"
    alert_engine.chat_id = "12345"

    with patch("httpx.AsyncClient.post") as mock_post:
        mock_post.return_value.raise_for_status = MagicMock()
        mock_post.return_value.status_code = 200
        
        success = await alert_engine.send_daily_summary(
            total_scanned=45,
            gold_count=2,
            silver_count=1,
            elapsed_time_sec=14.5
        )
        
        assert success is True
        mock_post.assert_called_once()
