from datetime import datetime
import httpx
import logging
from typing import Optional, List
from src.core.models import Auction, OpportunityTier, ItemDetails
from src.core.config import config
from src.utils.http_client import TGSS_GUIDED_SEARCH_URL, is_tgss_auction, resolve_portal_url

logger = logging.getLogger(__name__)

class AlertEngine:
    def __init__(self, bot_token: Optional[str] = None, chat_id: Optional[str] = None):
        self.bot_token = bot_token if bot_token is not None else config.TELEGRAM_BOT_TOKEN
        self.chat_id = chat_id if chat_id is not None else config.TELEGRAM_CHAT_ID
        self.api_url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage" if self.bot_token else None

    async def send_auction_alert(self, auction: Auction) -> bool:
        """Sends formatted Telegram alert(s) for GOLD and SILVER opportunities, delivering one message per product."""
        if not self.bot_token or not self.chat_id:
            logger.warning("Telegram alert skipped: TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID not configured.")
            return False

        from src.alerts.alert_filter import AlertFilter
        should_send, reason = AlertFilter.should_alert(auction)
        if not should_send:
            logger.info(f"Skipping alert for auction {auction.auction_id}: {reason}")
            return False

        total_items = len(auction.items)
        if total_items == 0:
            logger.info(f"Skipping alert for auction {auction.auction_id}: Auction has zero extracted items.")
            return False

        import asyncio
        from src.alerts.telegraph_publisher import TelegraphPublisher
        instant_view_url = TelegraphPublisher.create_auction_page(auction)

        portal_short = auction.portal_name.split(" ")[0] if auction.portal_name else "BOE"
        official_portal_url = resolve_portal_url(auction.url, auction.portal_id)
        is_tgss = is_tgss_auction(official_portal_url, auction.portal_id)

        official_button_text = (
            "🔍 Buscar Lote en TGSS (Búsqueda Avanzada)"
            if is_tgss
            else f"🌐 Ficha Oficial del Producto ({portal_short})"
        )

        keyboard_buttons = []
        if instant_view_url:
            keyboard_buttons.append([{"text": "⚡ Instant View Desplegable (Mercado & PDF)", "url": instant_view_url}])

        keyboard_buttons.append([{"text": official_button_text, "url": official_portal_url}])

        if is_tgss:
            keyboard_buttons.append([{"text": "🏛️ Búsqueda Guiada TGSS (Tipo y Provincia)", "url": TGSS_GUIDED_SEARCH_URL}])

        sent_count = 0
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                for idx, item in enumerate(auction.items, start=1):
                    message_html = self.format_product_message(auction, item, idx, total_items)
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
                        response = await client.post(self.api_url, json=payload)
                        response.raise_for_status()
                        sent_count += 1
                        logger.info(f"Telegram product alert ({idx}/{total_items}) successfully sent for {auction.auction_id} ({auction.valuation.tier.value}).")
                        if idx < total_items:
                            await asyncio.sleep(0.3)
                    except Exception as e:
                        logger.error(f"Failed to send Telegram product alert ({idx}/{total_items}) for auction {auction.auction_id}: {e}", exc_info=True)
            return sent_count > 0
        except Exception as e:
            logger.error(f"Failed to execute product alerts for auction {auction.auction_id}: {e}", exc_info=True)
            return False

    async def send_daily_summary(self, total_scanned: int, gold_count: int, silver_count: int, elapsed_time_sec: float) -> bool:
        """Sends a comprehensive daily execution digest report to Telegram with active database opportunities."""
        if not self.bot_token or not self.chat_id:
            return False

        from src.storage.database import DatabaseStorage
        from src.alerts.alert_filter import AlertFilter
        db = DatabaseStorage()
        raw_gold = db.query_opportunities("GOLD", limit=30)
        raw_silver = db.query_opportunities("SILVER", limit=30)

        now = datetime.now()
        gold_opps = []
        for opp in raw_gold:
            if opp.end_date:
                end_naive = opp.end_date.replace(tzinfo=None) if opp.end_date.tzinfo else opp.end_date
                if end_naive < now:
                    continue
            should_send, _ = AlertFilter.should_alert(opp)
            if should_send:
                gold_opps.append(opp)
                if len(gold_opps) >= 5:
                    break

        silver_opps = []
        for opp in raw_silver:
            if opp.end_date:
                end_naive = opp.end_date.replace(tzinfo=None) if opp.end_date.tzinfo else opp.end_date
                if end_naive < now:
                    continue
            should_send, _ = AlertFilter.should_alert(opp)
            if should_send:
                silver_opps.append(opp)
                if len(silver_opps) >= 5:
                    break

        opp_lines = []
        if gold_opps:
            opp_lines.append("🥇 <b>OPORTUNIDADES GOLD DESTACADAS:</b>")
            for opp in gold_opps:
                roi_val = opp.valuation.roi if opp.valuation else 0
                enp_val = opp.valuation.expected_net_profit if opp.valuation else 0
                title = opp.items[0].description if opp.items else opp.portal_name
                clean_url = resolve_portal_url(opp.url, opp.portal_id)
                opp_lines.append(f"• <a href='{clean_url}'><b>{opp.auction_id}</b></a> ({roi_val:.0f}% ROI | +{enp_val:,.0f}€)\n  <i>{title[:50]}</i>")

        if silver_opps:
            if opp_lines:
                opp_lines.append("")
            opp_lines.append("🥈 <b>OPORTUNIDADES SILVER DESTACADAS:</b>")
            for opp in silver_opps:
                roi_val = opp.valuation.roi if opp.valuation else 0
                enp_val = opp.valuation.expected_net_profit if opp.valuation else 0
                title = opp.items[0].description if opp.items else opp.portal_name
                clean_url = resolve_portal_url(opp.url, opp.portal_id)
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
    def _format_origin_block(auction: Auction) -> str:
        """Builds the portal origin header, exact lot identifiers, and safe direct link block for Telegram alerts."""
        import html
        from src.utils.text_cleaner import clean_html_text

        resolved_url = resolve_portal_url(auction.url, auction.portal_id)
        is_tgss = is_tgss_auction(resolved_url, auction.portal_id)
        link_label = "PORTAL TGSS (BÚSQUEDA)" if is_tgss else "FICHA DIRECTA DEL PRODUCTO"

        lines = [
            f"🏛️ <b>PORTAL DE ORIGEN:</b> {html.escape(auction.portal_name)}",
            f"📍 <b>{link_label}:</b> <a href=\"{resolved_url}\">{html.escape(auction.auction_id)}</a>",
        ]
        if auction.location:
            lines.append(f"🗺️ <b>Provincia / Ubicación:</b> {html.escape(auction.location)}")
        if auction.source_title:
            lines.append(f"🏷️ <b>Referencia Portal:</b> <code>{html.escape(clean_html_text(auction.source_title, max_length=140))}</code>")

        if is_tgss:
            location_label = html.escape(auction.location or "España")
            date_label = auction.end_date.strftime("%d/%m/%Y %H:%M") if auction.end_date else "No especificada"
            tasacion_label = f"{auction.valuation_amount:,.2f} €" if auction.valuation_amount else "N/D"
            lines.append(
                f"💡 <i>Para localizar este lote exacto en TGSS (Búsqueda Avanzada): "
                f"filtra por Provincia (<b>{location_label}</b>), Fecha (<b>{date_label}</b>) "
                f"y Tasación (<b>{tasacion_label}</b>).</i>"
            )
            if auction.source_details:
                compact_details = clean_html_text(auction.source_details, max_length=260)
                lines.append(f"🆔 <i>Identificadores TGSS:</i> {html.escape(compact_details)}")

        return "\n".join(lines) + "\n\n"

    @staticmethod
    def format_product_message(auction: Auction, item: ItemDetails, idx: int = 1, total_items: int = 1) -> str:
        """Formats a single product/item from an auction into an elegant, semantically structured HTML message for Telegram."""
        tier = auction.valuation.tier if auction.valuation else OpportunityTier.TRASH
        tier_label = "GOLD" if tier == OpportunityTier.GOLD else "SILVER"
        tier_icon = "🥇" if tier == OpportunityTier.GOLD else "🥈"
        
        counter_suffix = f" • ÍTEM {idx}/{total_items}" if total_items > 1 else ""
        tier_header = f"{tier_icon} <b>OPORTUNIDAD DE SUBASTA: {tier_label}{counter_suffix}</b>"
        
        val = auction.valuation
        is_vip = (val and val.is_vip_brand_match) or (item.brand and item.brand.lower() in [b.lower() for b in config.TARGET_BRANDS])
        vip_badge = "\n🎯 <b>MATCH WATCHLIST MARCA TARGET</b>" if is_vip else ""
        local_badge = f"\n📍 <b>OPORTUNIDAD LOCAL ({config.USER_LOCATION.upper()})</b>" if (val and val.is_local_opportunity) else ""

        time_str = AlertEngine.format_time_remaining(auction.end_date)
        
        ebp = val.expected_bid_price if val else 0.0
        enp = val.expected_net_profit if val else 0.0
        roi = val.roi if val else 0.0

        import html
        from src.core.models import HandlingCategory
        from src.utils.text_cleaner import clean_html_text

        extracted_title = f"{item.brand or ''} {item.model or ''}".strip()
        if not extracted_title or len(extracted_title) < 3:
            extracted_title = clean_html_text(item.description, max_length=60) if item.description else "Bien Mueble"

        brand_model = html.escape(extracted_title)
        category = html.escape(item.category or "General")
        specs = f"\n  ▫️ <b>Especificaciones:</b> <i>{html.escape(item.specifications)}</i>" if item.specifications else ""
        handling_badge = "🚗 Manejable (Coche / Casa)" if item.handling_type == HandlingCategory.MANAGEABLE else "🚚 Requiere Almacén / Furgoneta"
        
        market_info = ""
        if item.estimated_market_value > 0:
            total_item_emv = item.estimated_market_value * item.quantity
            market_info = (
                f"\n  🏷️ <b>Valor Reventa Estimado (EMV):</b> {total_item_emv:,.2f} €"
                f" ({item.estimated_market_value:,.2f} €/ud)\n"
                f"  📊 <b>Rango Mercado Secundario:</b> {item.market_price_min:,.2f} € — {item.market_price_max:,.2f} €/ud"
            )

        cleaned_desc = clean_html_text(item.description, max_length=180)
        source_detail_line = ""
        if auction.source_details:
            cleaned_source = clean_html_text(auction.source_details, max_length=320)
            if cleaned_source and cleaned_source.lower() != cleaned_desc.lower():
                source_detail_line = f"\n  ▫️ <b>Detalle Portal:</b> {html.escape(cleaned_source)}"
        item_block = (
            f"📦 <b>PRODUCTO: {brand_model}</b>\n"
            f"  ▫️ <b>Categoría:</b> {category}\n"
            f"  ▫️ <b>Unidades:</b> {item.quantity} u.\n"
            f"  ▫️ <b>Estado:</b> {html.escape(item.condition or 'No especificado')}\n"
            f"  ▫️ <b>Logística:</b> {handling_badge}"
            f"{market_info}"
            f"{specs}\n"
            f"  ▫️ <b>Descripción:</b> {html.escape(cleaned_desc)}"
            f"{source_detail_line}"
        )

        pdf_info = ""
        if auction.pdf_analysis:
            pdf = auction.pdf_analysis
            defects = "\n  ⚠️ <b>Defectos Identificados:</b> " + (", ".join(pdf.identified_defects_and_liabilities[:3]) if pdf.identified_defects_and_liabilities else "Ninguno reportado")
            risks = "\n  ⚡ <b>Factores de Riesgo:</b> " + (", ".join(pdf.key_risk_factors[:2]) if pdf.key_risk_factors else "Ninguno reportado")
            summary_text = f"\n  📝 <b>Resumen Pericial:</b> <i>{pdf.executive_summary}</i>" if pdf.executive_summary else ""
            pdf_info = f"\n📄 <b>AUDITORÍA DE DOCUMENTOS PDF ({auction.pdf_attachments_count}):</b>\n  ▫️ <b>Tipo:</b> {pdf.document_type}{summary_text}{defects}{risks}\n"
        elif auction.has_pdf_attachments:
            pdf_info = f"\n📄 <b>DOCUMENTOS PDF:</b> {auction.pdf_attachments_count} archivo(s) adjunto(s)\n"

        origin_line = AlertEngine._format_origin_block(auction)

        message = (
            f"{tier_header}{vip_badge}{local_badge}\n"
            f"{time_str}\n\n"
            f"{origin_line}"
            f"{item_block}\n\n"
            f"📊 <b>ANÁLISIS FINANCIERO DE LA SUBASTA:</b>\n"
            f"  💰 <b>Puja Recomendada (EBP):</b> {ebp:,.2f} €\n"
            f"  📈 <b>Beneficio Neto Estimado:</b> <b>+{enp:,.2f} €</b>\n"
            f"  📊 <b>Rentabilidad (ROI):</b> <b>{roi:.1f}%</b>\n"
            f"  ⚖️ <b>Tasación Oficial:</b> {auction.valuation_amount:,.2f} €\n"
            f"{pdf_info}\n"
            f"───────────────────\n"
            f"<i>Auction Tracker • Alerta por Producto ({auction.portal_name})</i>"
        )
        return message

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

        origin_line = AlertEngine._format_origin_block(auction)

        message = (
            f"{tier_header}{vip_badge}{local_badge}\n"
            f"{time_str}\n\n"
            f"{origin_line}"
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
