import pytest
from unittest.mock import MagicMock, patch
from src.core.models import Auction, ItemDetails, PdfAnalysis, HandlingCategory
from src.alerts.bot_listener import TelegramBotListener

@pytest.fixture
def mock_auction():
    return Auction(
        auction_id="SUB-JV-2026-264374",
        url="https://subastas.boe.es/test",
        status="Active",
        valuation_amount=300000.0,
        items=[
            ItemDetails(
                category="Vehicles",
                brand="JONGERT",
                model="22D",
                specifications="Eslora 23.2m",
                description="Velero Jongert 22D de acero",
                quantity=1,
                condition="Used",
                handling_type=HandlingCategory.BULK_WAREHOUSE,
                estimated_market_value=380000.0,
                market_price_min=250000.0,
                market_price_max=520000.0
            )
        ],
        pdf_analysis=PdfAnalysis(
            document_type="Pliego de Condiciones",
            asset_condition_score="GOOD",
            operational_status="Requires Repairs",
            identified_defects_and_liabilities=["Falta vela de mesana", "Falta instrumentación"],
            key_risk_factors=["Cargas desconocidas"],
            quantitative_metrics=[]
        )
    )

def test_bot_listener_format_market(mock_auction):
    listener = TelegramBotListener(bot_token="fake_token", chat_id="12345")
    text = listener.format_market_breakdown(mock_auction)
    assert "DESGLOSE DE MERCADO" in text
    assert "380,000.00 €" in text
    assert "REQUIERE ALMACÉN" in text

def test_bot_listener_format_pdf(mock_auction):
    listener = TelegramBotListener(bot_token="fake_token", chat_id="12345")
    text = listener.format_pdf_audit(mock_auction)
    assert "AUDITORÍA DE DOCUMENTOS PDF" in text
    assert "Falta vela de mesana" in text
    assert "GOOD" in text

def test_bot_listener_handle_callback_query(mock_auction):
    listener = TelegramBotListener(bot_token="fake_token", chat_id="12345")
    listener.answer_callback_query = MagicMock(return_value=True)
    listener.send_message = MagicMock(return_value=True)
    
    cb_data = {
        "id": "cb123",
        "data": "market_SUB-JV-2026-264374",
        "message": {"message_id": 999}
    }
    
    with patch("src.alerts.bot_listener.Storage.load_auction", return_value=mock_auction):
        res = listener.handle_callback_query(cb_data)
        assert res is True
        listener.send_message.assert_called_once()

def test_bot_listener_slash_commands(mock_auction):
    listener = TelegramBotListener(bot_token="fake_token", chat_id="12345")
    listener.send_message = MagicMock(return_value=True)

    with patch("src.storage.database.DatabaseStorage.query_top_opportunities", return_value=[mock_auction]), \
         patch("src.storage.database.DatabaseStorage.search_auctions", return_value=[mock_auction]), \
         patch("src.storage.database.DatabaseStorage.query_by_budget", return_value=[mock_auction]), \
         patch("src.storage.database.DatabaseStorage.get_stats", return_value={"total": 10, "gold": 2, "silver": 3, "trash": 5, "portals": {"BOE": 10}}):

        res_top = listener.handle_command("/top")
        assert "TOP OPORTUNIDADES" in res_top
        assert "SUB-JV-2026-264374" in res_top

        res_search = listener.handle_command("/buscar jongert")
        assert "RESULTADOS DE BÚSQUEDA" in res_search

        res_budget = listener.handle_command("/presupuesto 500000")
        assert "OPORTUNIDADES PARA PRESUPUESTO" in res_budget

        res_stats = listener.handle_command("/stats")
        assert "ESTADÍSTICAS DEL SISTEMA" in res_stats
        assert "Total Subastas Registradas:" in res_stats
        assert "10" in res_stats

        res_help = listener.handle_command("/help")
        assert "BOT DE CONTROL INTERACTIVO" in res_help

        with patch.object(listener, "delete_message", return_value=True):
            res_clean = listener.handle_command("/limpiar 10", last_message_id=500)
            assert "Chat limpiado" in res_clean
            assert "10" in res_clean

