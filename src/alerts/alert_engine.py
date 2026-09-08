from datetime import datetime
import httpx
import logging
from typing import Optional
from src.core.models import Auction, OpportunityTier
from src.core.config import config

logger = logging.getLogger(__name__)

class AlertEngine:
    def __init__(self, bot_token: Optional[str] = None, chat_id: Optional[str] = None):
        self.bot_token = bot_token if bot_token is not None else config.TELEGRAM_BOT_TOKEN
        self.chat_id = chat_id if chat_id is not None else config.TELEGRAM_CHAT_ID
        self.api_url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage" if self.bot_token else None

    async def send_auction_alert(self, auction: Auction) -> bool:
        """Sends a formatted Telegram alert for GOLD and SILVER opportunities."""
        if not self.bot_token or not self.chat_id:
            logger.warning("Telegram alert skipped: TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID not configured.")
            return False

        from src.alerts.alert_filter import AlertFilter
        should_send, reason = AlertFilter.should_alert(auction)
        if not should_send:
            logger.info(f"Skipping alert for auction {auction.auction_id}: {reason}")
            return False

        message_html = self.format_auction_message(auction)

        from src.alerts.telegraph_publisher import TelegraphPublisher
        instant_view_url = TelegraphPublisher.create_auction_page(auction)

        portal_short = auction.portal_name.split(" ")[0] if auction.portal_name else "BOE"
        clean_url = auction.url.replace("boe.es.", "boe.es").replace("/./", "/")
        keyboard_buttons = []
        if instant_view_url:
            keyboard_buttons.append([{"text": "⚡ Instant View Desplegable (Mercado & PDF)", "url": instant_view_url}])
        
        keyboard_buttons.append([{"text": f"🌐 Ficha Oficial ({portal_short})", "url": clean_url}])

        payload = {
            "chat_id": self.chat_id,
            "text": message_html,
            "parse_mode": "HTML",
            "disable_web_page_preview": False,
            "reply_markup": {
                "inline_keyboard": keyboard_buttons
            }
        }

        try:
            async with httpx.AsyncClient(timeout=10) as client:
                response = await client.post(self.api_url, json=payload)
                response.raise_for_status()
                logger.info(f"Telegram alert successfully sent for auction {auction.auction_id} ({auction.valuation.tier.value}).")
                return True
        except Exception as e:
            logger.error(f"Failed to send Telegram alert for auction {auction.auction_id}: {e}", exc_info=True)
            return False

    async def send_daily_summary(self, total_scanned: int, gold_count: int, silver_count: int, elapsed_time_sec: float) -> bool:
        """Sends a comprehensive daily execution digest report to Telegram with active database opportunities."""
        if not self.bot_token or not self.chat_id:
            return False

        from src.storage.database import DatabaseStorage
        db = DatabaseStorage()
        gold_opps = db.query_opportunities("GOLD", limit=5)
        silver_opps = db.query_opportunities("SILVER", limit=5)

        opp_lines = []
        if gold_opps:
            opp_lines.append("🥇 <b>OPORTUNIDADES GOLD DESTACADAS:</b>")
            for opp in gold_opps:
                roi_val = opp.valuation.roi if opp.valuation else 0
                enp_val = opp.valuation.expected_net_profit if opp.valuation else 0
                title = opp.items[0].description if opp.items else opp.portal_name
                clean_url = opp.url.replace("boe.es.", "boe.es").replace("/./", "/")
                opp_lines.append(f"• <a href='{clean_url}'><b>{opp.auction_id}</b></a> ({roi_val:.0f}% ROI | +{enp_val:,.0f}€)\n  <i>{title[:50]}</i>")

        if silver_opps:
            if opp_lines:
                opp_lines.append("")
            opp_lines.append("🥈 <b>OPORTUNIDADES SILVER DESTACADAS:</b>")
            for opp in silver_opps:
                roi_val = opp.valuation.roi if opp.valuation else 0
                enp_val = opp.valuation.expected_net_profit if opp.valuation else 0
                title = opp.items[0].description if opp.items else opp.portal_name
                clean_url = opp.url.replace("boe.es.", "boe.es").replace("/./", "/")
                opp_lines.append(f"• <a href='{clean_url}'><b>{opp.auction_id}</b></a> ({roi_val:.0f}% ROI | +{enp_val:,.0f}€)\n  <i>{title[:50]}</i>")

        opp_section = "\n".join(opp_lines) if opp_lines else "<i>No hay oportunidades activas en cartera.</i>"

        message = (
            "☕ <b>BOE AUCTION TRACKER • RESUMEN DIARIO DE RESULTADOS</b>\n\n"
            "📊 <b>CARTERA ACTIVA EN BASE DE DATOS:</b>\n"
            f"  🥇 <b>Oportunidades GOLD:</b> {gold_count}\n"
            f"  🥈 <b>Oportunidades SILVER:</b> {silver_count}\n"
            f"  📁 <b>Total Subastas Registradas:</b> {total_scanned}\n"
            f"  ⏱️ <b>Tiempo de Ejecución:</b> {elapsed_time_sec:.1f}s\n\n"
            f"{opp_section}\n\n"
            "───────────────────\n"
            "<i>BOE Auction Tracker • Reporte Diario</i>"
        )

        payload = {
            "chat_id": self.chat_id,
            "text": message,
            "parse_mode": "HTML",
            "disable_web_page_preview": True
        }

        try:
            async with httpx.AsyncClient(timeout=10) as client:
                response = await client.post(self.api_url, json=payload)
                response.raise_for_status()
                logger.info("Daily summary digest successfully sent to Telegram.")
                return True
        except Exception as e:
            logger.error(f"Failed to send daily summary digest to Telegram: {e}")
            return False

    @staticmethod
    def format_time_remaining(end_date: Optional[datetime]) -> str:
        """Formats the remaining time before auction end date in a human-readable string."""
        if not end_date:
            return "⏳ <b>Cierre de Pujas:</b> Fecha no especificada"

        if end_date.tzinfo is not None:
            end_date = end_date.replace(tzinfo=None)
        now = datetime.now()
        if end_date <= now:
            return "⏳ <b>Cierre de Pujas:</b> Subasta finalizada"

        diff = end_date - now
        days = diff.days
        hours, remainder = divmod(diff.seconds, 3600)
        minutes, _ = divmod(remainder, 60)

        date_str = end_date.strftime("%d/%m/%Y a las %H:%M")
        if days > 0:
            return f"⏳ <b>Cierre de Pujas:</b> Quedan {days}d {hours}h ({date_str})"
        elif hours > 0:
            return f"⏳ <b>Cierre de Pujas:</b> ¡Cierra hoy! Quedan {hours}h {minutes}m ({date_str})"
        else:
            return f"⏳ <b>Cierre de Pujas:</b> ¡ÚLTIMOS {minutes} MINUTOS! ({date_str})"

    @staticmethod
    def format_auction_message(auction: Auction) -> str:
        """Formats auction details into an elegant, semantically structured HTML message for Telegram."""
        tier = auction.valuation.tier if auction.valuation else OpportunityTier.TRASH
        tier_header = f"🥇 <b>OPORTUNIDAD DE SUBASTA: GOLD</b>" if tier == OpportunityTier.GOLD else f"🥈 <b>OPORTUNIDAD DE SUBASTA: SILVER</b>"
        
        val = auction.valuation
        vip_badge = "\n🎯 <b>MATCH WATCHLIST MARCA TARGET</b>" if (val and val.is_vip_brand_match) else ""
        local_badge = f"\n📍 <b>OPORTUNIDAD LOCAL ({config.USER_LOCATION.upper()})</b>" if (val and val.is_local_opportunity) else ""

        time_str = AlertEngine.format_time_remaining(auction.end_date)
        
        ebp = val.expected_bid_price if val else 0.0
        enp = val.expected_net_profit if val else 0.0
        roi = val.roi if val else 0.0

        import html
        from src.core.models import HandlingCategory
        items_summary = []
        for idx, item in enumerate(auction.items, start=1):
            from src.utils.text_cleaner import clean_html_text
            extracted_title = f"{item.brand or ''} {item.model or ''}".strip()
            if not extracted_title or len(extracted_title) < 3:
                extracted_title = clean_html_text(item.description, max_length=50) if item.description else "Bien Mueble"

            brand_model = html.escape(extracted_title)
            category = html.escape(item.category or "General")
            specs = f"\n  ▫️ <b>Especificaciones:</b> <i>{html.escape(item.specifications)}</i>" if item.specifications else ""
            handling_badge = "🚗 Manejable (Coche / Casa)" if item.handling_type == HandlingCategory.MANAGEABLE else "🚚 Requiere Almacén / Furgoneta"
            
            market_info = ""
            if item.estimated_market_value > 0:
                total_item_emv = item.estimated_market_value * item.quantity
                market_info = (
                    f"\n  🏷️ <b>Valor Reventa Estimado (EMV):</b> {total_item_emv:,.2f} € ({item.estimated_market_value:,.2f} €/ud)"
                    f"\n  📊 <b>Rango Mercado Secundario:</b> {item.market_price_min:,.2f} € — {item.market_price_max:,.2f} €/ud"
                )

            from src.utils.text_cleaner import clean_html_text
            cleaned_desc = clean_html_text(item.description, max_length=140)
            item_block = (
                f"📦 <b>LOTE #{idx}: {brand_model}</b>\n"
                f"  ▫️ <b>Categoría:</b> {category}\n"
                f"  ▫️ <b>Unidades:</b> {item.quantity} u.\n"
                f"  ▫️ <b>Estado:</b> {html.escape(item.condition)}\n"
                f"  ▫️ <b>Logística:</b> {handling_badge}"
                f"{market_info}"
                f"{specs}\n"
                f"  ▫️ <b>Descripción:</b> {html.escape(cleaned_desc)}"
            )
            items_summary.append(item_block)

        items_str = "\n\n".join(items_summary) if items_summary else "📦 <b>LOTE:</b> Sin detalles específicos de ítems."

        pdf_info = ""
        if auction.pdf_analysis:
            pdf = auction.pdf_analysis
            defects = "\n  ⚠️ <b>Defectos Identificados:</b> " + (", ".join(pdf.identified_defects_and_liabilities[:3]) if pdf.identified_defects_and_liabilities else "Ninguno reportado")
            risks = "\n  ⚡ <b>Factores de Riesgo:</b> " + (", ".join(pdf.key_risk_factors[:2]) if pdf.key_risk_factors else "Ninguno reportado")
            summary_text = f"\n  📝 <b>Resumen Pericial:</b> <i>{pdf.executive_summary}</i>" if pdf.executive_summary else ""
            pdf_info = f"\n📄 <b>AUDITORÍA DE DOCUMENTOS PDF ({auction.pdf_attachments_count}):</b>\n  ▫️ <b>Tipo:</b> {pdf.document_type}{summary_text}{defects}{risks}\n"
        elif auction.has_pdf_attachments:
            pdf_info = f"\n📄 <b>DOCUMENTOS PDF:</b> {auction.pdf_attachments_count} archivo(s) adjunto(s)\n"

        message = (
            f"{tier_header}{vip_badge}{local_badge}\n"
            f"{time_str}\n\n"
            f"🏛️ <b>PORTAL DE ORIGEN:</b> {auction.portal_name}\n"
            f"📍 <b>FICHA SUBASTA:</b> <a href=\"{auction.url}\">{auction.auction_id}</a>\n\n"
            f"📊 <b>ANÁLISIS ESTRATÉGICO & FINANCIERO:</b>\n"
            f"  💰 <b>Puja Recomendada (EBP):</b> {ebp:,.2f} €\n"
            f"  📈 <b>Beneficio Neto Estimado:</b> <b>+{enp:,.2f} €</b>\n"
            f"  📊 <b>Rentabilidad (ROI):</b> <b>{roi:.1f}%</b>\n"
            f"  ⚖️ <b>Tasación Oficial:</b> {auction.valuation_amount:,.2f} €\n\n"
            f"{items_str}\n"
            f"{pdf_info}\n"
            f"───────────────────\n"
            f"<i>Auction Tracker • Notificación Multi-Portal ({auction.portal_name})</i>"
        )
        return message
