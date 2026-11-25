import time
import logging
import httpx
from typing import Optional, Dict, Any
from src.core.config import config
from src.storage.storage import Storage
from src.core.models import Auction
from src.utils.http_client import resolve_portal_url

logger = logging.getLogger(__name__)

class TelegramBotListener:
    def __init__(self, bot_token: Optional[str] = None, chat_id: Optional[str] = None):
        self.bot_token = bot_token or config.TELEGRAM_BOT_TOKEN
        self.chat_id = chat_id or config.TELEGRAM_CHAT_ID
        if not self.bot_token:
            raise ValueError("TELEGRAM_BOT_TOKEN is not configured.")
        self.api_url = f"https://api.telegram.org/bot{self.bot_token}"
        self.offset = 0
        self.client = httpx.Client(timeout=10)

    def close(self):
        """Closes the underlying HTTP client session."""
        self.client.close()

    def answer_callback_query(self, callback_query_id: str, text: str = "Cargando detalles...") -> bool:
        """Answers a callback query to acknowledge button tap on Telegram client."""
        url = f"{self.api_url}/answerCallbackQuery"
        try:
            r = self.client.post(url, json={"callback_query_id": callback_query_id, "text": text})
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
            r = self.client.post(url, json=payload)
            r.raise_for_status()
            return True
        except Exception as e:
            logger.error(f"Failed to send message: {e}")
            return False

    def delete_message(self, message_id: int) -> bool:
        """Deletes a specific message in the configured chat by ID."""
        url = f"{self.api_url}/deleteMessage"
        payload = {
            "chat_id": self.chat_id,
            "message_id": message_id
        }
        try:
            r = self.client.post(url, json=payload)
            return r.status_code == 200
        except Exception as e:
            logger.debug(f"Failed to delete message {message_id}: {e}")
            return False

    def clean_chat_history(self, last_message_id: Optional[int], count: int = 30) -> int:
        """Attempts to delete the last N messages prior to and including last_message_id."""
        if not last_message_id:
            return 0
        deleted_count = 0
        for msg_id in range(last_message_id, max(0, last_message_id - count), -1):
            if self.delete_message(msg_id):
                deleted_count += 1
        return deleted_count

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

    def format_auction_summary_card(self, auction: Auction) -> str:
        """Formats a compact summary card for query command results."""
        val = auction.valuation
        roi = val.roi if val else 0.0
        ebp = val.expected_bid_price if val else 0.0
        tier = val.tier.value if val else "UNKNOWN"
        badge = "🥇 GOLD" if tier == "GOLD" else "🥈 SILVER" if tier == "SILVER" else "⚪ TRASH"

        item_desc = "Lote de bienes"
        if auction.items:
            first = auction.items[0]
            item_desc = f"{first.brand or ''} {first.model or first.category}".strip()

        resolved_url = resolve_portal_url(auction.url, auction.portal_id)
        return (
            f"<b>{badge}</b> | <code>{auction.auction_id}</code>\n"
            f"📦 <b>{item_desc}</b> ({auction.portal_name})\n"
            f"💰 <b>Puja Rec:</b> {ebp:,.2f} € | 📈 <b>ROI:</b> {roi:.1f}%\n"
            f"🔗 <a href='{resolved_url}'>Ver Ficha en {auction.portal_name}</a>\n"
        )

    def handle_command(self, text: str, last_message_id: Optional[int] = None) -> str:
        """Parses and executes an incoming slash command, returning the HTML response."""
        parts = text.strip().split()
        if not parts:
            return self.get_help_text()

        cmd = parts[0].lower()
        if "@" in cmd:
            cmd = cmd.split("@")[0]

        args = parts[1:]

        from src.storage.storage import _db

        if cmd in ["/top", "/gold"]:
            items = _db.query_top_opportunities(limit=5)
            if not items:
                return "<i>No se encontraron oportunidades GOLD/SILVER activas en la base de datos.</i>"
            lines = ["🏆 <b>TOP OPORTUNIDADES ACTIVAS DE SUBASTA</b>\n"]
            for a in items:
                lines.append(self.format_auction_summary_card(a))
            return "\n".join(lines)

        elif cmd in ["/buscar", "/search"]:
            if not args:
                return "⚠️ <b>Uso correcto:</b> <code>/buscar <palabra></code>\n<i>Ejemplo: /buscar portatil</i>"
            query = " ".join(args)
            items = _db.search_auctions(query, limit=5)
            if not items:
                return f"🔍 No se encontraron subastas para <b>'{query}'</b>."
            lines = [f"🔍 <b>RESULTADOS DE BÚSQUEDA PARA: '{query}'</b>\n"]
            for a in items:
                lines.append(self.format_auction_summary_card(a))
            return "\n".join(lines)

        elif cmd in ["/presupuesto", "/budget"]:
            if not args:
                return "⚠️ <b>Uso correcto:</b> <code>/presupuesto <euros></code>\n<i>Ejemplo: /presupuesto 1500</i>"
            try:
                max_b = float(args[0].replace("€", "").replace(",", "."))
            except ValueError:
                return "⚠️ Indica un número válido. <i>Ejemplo: /presupuesto 2000</i>"

            items = _db.query_by_budget(max_b, limit=5)
            if not items:
                return f"💸 No hay oportunidades con puja recomendada menor o igual a <b>{max_b:,.2f} €</b>."
            lines = [f"💸 <b>OPORTUNIDADES PARA PRESUPUESTO <= {max_b:,.2f} €</b>\n"]
            for a in items:
                lines.append(self.format_auction_summary_card(a))
            return "\n".join(lines)

        elif cmd in ["/limpiar", "/clear"]:
            count = 30
            if args:
                try:
                    count = min(100, max(1, int(args[0])))
                except ValueError:
                    pass

            deleted = self.clean_chat_history(last_message_id=last_message_id, count=count)
            return f"🧹 <b>Chat limpiado con éxito.</b> ({deleted} mensajes eliminados)"

        elif cmd == "/stats":
            stats = _db.get_stats()
            lines = [
                "📊 <b>ESTADÍSTICAS DEL SISTEMA DE SUBASTAS</b>\n",
                f"📂 <b>Total Subastas Registradas:</b> {stats['total']}",
                f"🥇 <b>Oportunidades GOLD:</b> {stats['gold']}",
                f"🥈 <b>Oportunidades SILVER:</b> {stats['silver']}",
                f"🗑️ <b>Descartadas (TRASH):</b> {stats['trash']}\n",
                "🌐 <b>Desglose por Portal Originario:</b>"
            ]
            for portal, count in stats.get("portals", {}).items():
                lines.append(f"  • <b>{portal}:</b> {count} subastas")
            return "\n".join(lines)

        elif cmd in ["/start", "/help"]:
            return self.get_help_text()

        return f"❓ Comando no reconocido: <code>{cmd}</code>\nEscribe /help para ver la lista de comandos disponibles."

    def get_help_text(self) -> str:
        return (
            "🤖 <b>BOT DE CONTROL INTERACTIVO - BOE AUCTION TRACKER</b>\n\n"
            "Puedes enviar los siguientes comandos al bot:\n"
            "▫️ /top - Muestra las 5 mejores subastas GOLD/SILVER por ROI.\n"
            "▫️ /buscar <i>&lt;palabra&gt;</i> - Busca subastas por concepto (ej. <code>/buscar electronica</code>).\n"
            "▫️ /presupuesto <i>&lt;euros&gt;</i> - Filtra oportunidades por presupuesto máximo (ej. <code>/presupuesto 1500</code>).\n"
            "▫️ /limpiar <i>[cantidad]</i> - Elimina los últimos mensajes del chat (ej. <code>/limpiar 20</code>).\n"
            "▫️ /stats - Muestra estadísticas globales del sistema y portales.\n"
            "▫️ /help - Muestra este menú de ayuda."
        )

    def poll_updates(self) -> int:
        """Polls for new updates (callback queries and text commands) from Telegram Bot API."""
        url = f"{self.api_url}/getUpdates"
        params = {"offset": self.offset, "timeout": 2}
        count = 0
        try:
            r = self.client.get(url, params=params)
            if r.status_code == 200:
                data = r.json()
                updates = data.get("result", [])
                for update in updates:
                    self.offset = update["update_id"] + 1
                    count += 1
                    if "callback_query" in update:
                        self.handle_callback_query(update["callback_query"])
                    elif "message" in update:
                        msg = update["message"]
                        text = msg.get("text", "")
                        if text.startswith("/"):
                            msg_id = msg.get("message_id")
                            response = self.handle_command(text, last_message_id=msg_id)
                            self.send_message(response, reply_to_message_id=msg_id)
        except Exception as e:
            logger.debug(f"Poll updates cycle: {e}")
        return count


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
    logger.info("Starting 24/7 Telegram Bot Listener polling loop...")
    listener = TelegramBotListener()
    while True:
        try:
            listener.poll_updates()
            time.sleep(1)
        except KeyboardInterrupt:
            logger.info("Bot listener stopped by user.")
            break
        except Exception as e:
            logger.error(f"Error in listener loop: {e}")
            time.sleep(5)


