import time
import logging
import httpx
from typing import Optional, Dict, Any
from src.core.config import config
from src.utils.storage import Storage
from src.core.models import Auction

logger = logging.getLogger(__name__)

class TelegramBotListener:
    def __init__(self, bot_token: Optional[str] = None, chat_id: Optional[str] = None):
        self.bot_token = bot_token or config.TELEGRAM_BOT_TOKEN
        self.chat_id = chat_id or config.TELEGRAM_CHAT_ID
        if not self.bot_token:
            raise ValueError("TELEGRAM_BOT_TOKEN is not configured.")
        self.api_url = f"https://api.telegram.org/bot{self.bot_token}"
        self.offset = 0

    def answer_callback_query(self, callback_query_id: str, text: str = "Cargando detalles...") -> bool:
        """Answers a callback query to acknowledge button tap on Telegram client."""
        url = f"{self.api_url}/answerCallbackQuery"
        try:
            with httpx.Client(timeout=10) as client:
                r = client.post(url, json={"callback_query_id": callback_query_id, "text": text})
                return r.status_code == 200
        except Exception as e:
            logger.error(f"Failed to answer callback query {callback_query_id}: {e}")
            return False

    def send_message(self, text: str, reply_to_message_id: Optional[int] = None) -> bool:
        """Sends a markdown/HTML message to the configured chat."""
        url = f"{self.api_url}/sendMessage"
        payload = {
            "chat_id": self.chat_id,
            "text": text,
            "parse_mode": "HTML",
            "disable_web_page_preview": True
        }
        if reply_to_message_id:
            payload["reply_to_message_id"] = reply_to_message_id

        try:
            with httpx.Client(timeout=10) as client:
                r = client.post(url, json=payload)
                r.raise_for_status()
                return True
        except Exception as e:
            logger.error(f"Failed to send message: {e}")
            return False

    def format_market_breakdown(self, auction: Auction) -> str:
        """Formats detailed market prices breakdown for lot items."""
        lines = [f"📊 <b>DESGLOSE DE MERCADO SECUNDARIO</b>", f"📍 <b>Subasta:</b> <code>{auction.auction_id}</code>\n"]
        if not auction.items:
            lines.append("<i>Sin ítems detallados.</i>")
            return "\n".join(lines)

        for idx, item in enumerate(auction.items, 1):
            badge = "🚗 [Coche/Casa]" if item.handling_type.value == "MANAGEABLE" else "🚚 [REQUIERE ALMACÉN/FURGONETA]"
            lines.append(f"<b>Ítem #{idx}: {item.brand or ''} {item.model or item.category}</b>")
            lines.append(f"  ▫️ <b>Categoría:</b> {item.category}")
            lines.append(f"  ▫️ <b>Unidades:</b> {item.quantity} u.")
            lines.append(f"  ▫️ <b>Logística:</b> {badge}")
            lines.append(f"  💰 <b>Valor Mediano Mercado (EMV):</b> {item.estimated_market_value:,.2f} €")
            lines.append(f"  📈 <b>Rango Venta Rápida:</b> {item.market_price_min:,.2f} € - {item.market_price_max:,.2f} €")
            if item.specifications:
                lines.append(f"  📝 <b>Especificaciones:</b> {item.specifications}")
            lines.append("")

        return "\n".join(lines)

    def format_pdf_audit(self, auction: Auction) -> str:
        """Formats detailed PDF court edict audit & risk report."""
        lines = [f"📄 <b>AUDITORÍA DE DOCUMENTOS PDF Y PERITAJE</b>", f"📍 <b>Subasta:</b> <code>{auction.auction_id}</code>\n"]
        if not auction.pdf_analysis:
            lines.append("<i>No hay análisis pericial en PDF disponible para esta subasta.</i>")
            return "\n".join(lines)

        pdf = auction.pdf_analysis
        lines.append(f"▫️ <b>Tipo de Documento:</b> {pdf.document_type}")
        lines.append(f"▫️ <b>Estado Físico Peritado:</b> <b>{pdf.asset_condition_score}</b>")
        lines.append(f"▫️ <b>Estado Operativo:</b> {pdf.operational_status}\n")

        if pdf.identified_defects_and_liabilities:
            lines.append("⚠️ <b>DEFECTOS Y TACHAS IDENTIFICADAS:</b>")
            for d in pdf.identified_defects_and_liabilities:
                lines.append(f"  • {d}")
            lines.append("")

        if pdf.key_risk_factors:
            lines.append("⚡ <b>FACTORES DE RIESGO:</b>")
            for r in pdf.key_risk_factors:
                lines.append(f"  • {r}")
            lines.append("")

        if pdf.quantitative_metrics:
            lines.append("📏 <b>MÉTRICAS CUANTITATIVAS PERICIALES:</b>")
            for m in pdf.quantitative_metrics[:8]:
                unit_str = f" {m.unit}" if m.unit else ""
                lines.append(f"  • <b>{m.name}:</b> {m.value}{unit_str}")

        return "\n".join(lines)

    def handle_callback_query(self, callback_query: Dict[str, Any]) -> bool:
        """Handles an incoming callback query when user taps an inline button."""
        cb_id = callback_query.get("id")
        data = callback_query.get("data", "")
        message = callback_query.get("message", {})
        msg_id = message.get("message_id")

        if not data or not cb_id:
            return False

        logger.info(f"Processing callback query: '{data}'")
        self.answer_callback_query(cb_id, "Procesando solicitud...")

        if "_" not in data:
            return False

        action, auction_id = data.split("_", 1)
        auction = Storage.load_auction(auction_id)

        if not auction:
            self.send_message(f"⚠️ No se encontró la subasta <code>{auction_id}</code> en el almacenamiento local.", reply_to_message_id=msg_id)
            return False

        if action == "market":
            reply_text = self.format_market_breakdown(auction)
        elif action == "pdf":
            reply_text = self.format_pdf_audit(auction)
        else:
            reply_text = f"Acción desconocida: {action}"

        return self.send_message(reply_text, reply_to_message_id=msg_id)

    def poll_updates(self) -> int:
        """Polls for new updates from Telegram Bot API."""
        url = f"{self.api_url}/getUpdates"
        params = {"offset": self.offset, "timeout": 2}
        count = 0
        try:
            with httpx.Client(timeout=5) as client:
                r = client.get(url, params=params)
                if r.status_code == 200:
                    data = r.json()
                    updates = data.get("result", [])
                    for update in updates:
                        self.offset = update["update_id"] + 1
                        count += 1
                        if "callback_query" in update:
                            self.handle_callback_query(update["callback_query"])
        except Exception as e:
            logger.debug(f"Poll updates cycle: {e}")
        return count
