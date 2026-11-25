import json
import logging
import httpx
from typing import Optional, List, Dict, Any
from src.core.models import Auction, HandlingCategory
from src.utils.http_client import resolve_portal_url

logger = logging.getLogger(__name__)

class TelegraphPublisher:
    _access_token: Optional[str] = None

    @classmethod
    def get_access_token(cls) -> Optional[str]:
        """Retrieves or creates a Telegraph API access token."""
        if cls._access_token:
            return cls._access_token

        try:
            with httpx.Client(timeout=10) as client:
                r = client.get("https://api.telegra.ph/createAccount", params={"short_name": "AuctionTracker", "author_name": "Auction Tracker Pro"})
                if r.status_code == 200:
                    data = r.json()
                    cls._access_token = data.get("result", {}).get("access_token")
                    return cls._access_token
        except Exception as e:
            logger.error(f"Failed to create Telegraph API account: {e}")
        return None

    @classmethod
    def create_auction_page(cls, auction: Auction) -> Optional[str]:
        """Creates a zero-latency Telegraph Instant View executive summary page for 1-Click bidding."""
        token = cls.get_access_token()
        if not token:
            return None

        content_nodes: List[Dict[str, Any]] = []

        from src.alerts.alert_engine import AlertEngine
        time_text = AlertEngine.format_time_remaining(auction.end_date)
        portal_name = auction.portal_name if auction.portal_name else "BOE"

        # 1. Header & Executive Bidding Strategy
        content_nodes.extend([
            {"tag": "h2", "children": [f"🚀 Ficha Ejecutiva de Subasta: {auction.auction_id}"]},
            {
                "tag": "p",
                "children": [
                    {"tag": "b", "children": ["Portal de Origen: "]}, f"{portal_name} | ",
                    {"tag": "b", "children": ["Ubicación: "]}, f"{auction.location or 'España'} | ",
                    {"tag": "b", "children": ["Estado: "]}, f"{auction.status}"
                ]
            },
            {"tag": "p", "children": [time_text.replace("<b>", "").replace("</b>", "")]},
            {"tag": "p", "children": [{"tag": "a", "attrs": {"href": resolve_portal_url(auction.url, auction.portal_id)}, "children": ["🔗 Enlace Directo a la Subasta / Puja Oficial"]}]},
        ])
        if auction.source_title:
            content_nodes.append({"tag": "p", "children": [{"tag": "b", "children": ["Referencia Portal: "]}, auction.source_title]})
        if auction.source_details:
            content_nodes.append({"tag": "p", "children": [{"tag": "b", "children": ["Detalle Oficial del Portal: "]}, auction.source_details]})
        content_nodes.append({"tag": "hr"})

        # 2. Financial Valuation Block & Costs Breakdown
        if auction.valuation:
            val = auction.valuation
            content_nodes.extend([
                {"tag": "h3", "children": ["📊 Análisis Financiero & Estrategia de Puja"]},
                {
                    "tag": "p",
                    "children": [
                        "🎯 ", {"tag": "b", "children": ["Puja Máxima Recomendada (EBP): "]}, f"{val.expected_bid_price:,.2f} €"
                    ]
                },
                {
                    "tag": "p",
                    "children": [
                        "💰 ", {"tag": "b", "children": ["Beneficio Neto Estimado (ENP): "]}, f"{val.expected_net_profit:,.2f} €"
                    ]
                },
                {
                    "tag": "p",
                    "children": [
                        "📈 ", {"tag": "b", "children": ["Rentabilidad Estimada (ROI): "]}, f"{val.roi:.1f}%"
                    ]
                },
                {
                    "tag": "p",
                    "children": [
                        "⚖️ ", {"tag": "b", "children": ["Valoración Judicial Oficial: "]}, f"{auction.valuation_amount:,.2f} €"
                    ]
                },
                {
                    "tag": "p",
                    "children": [
                        "🚚 ", {"tag": "b", "children": ["Gastos Estimados de Logística (ELC): "]}, f"{val.logistics_costs:,.2f} €"
                    ]
                },
                {
                    "tag": "p",
                    "children": [
                        "🏛️ ", {"tag": "b", "children": ["Impuestos / Tasas (ETC - 10%): "]}, f"{val.transaction_costs:,.2f} €"
                    ]
                },
                {"tag": "hr"}
            ])

        # 3. Lot Items & Secondary Market Recommerce Channels
        if auction.items:
            content_nodes.append({"tag": "h3", "children": ["📦 Desglose de Lote & Precios de Mercado Secundario"]})
            for idx, item in enumerate(auction.items, 1):
                badge = "🚗 [Transbordo Ligero]" if item.handling_type == HandlingCategory.MANAGEABLE else "🚚 [REQUIERE FURGONETA/MUDANZA]"
                content_nodes.extend([
                    {"tag": "h4", "children": [f"Lote #{idx}: {item.brand or ''} {item.model or item.category}"]},
                    {"tag": "p", "children": [f"Categoría: {item.category or 'General'} | Cantidad: {item.quantity} u."]},
                    {"tag": "p", "children": [f"Logística: {badge}"]},
                    {"tag": "p", "children": [f"Valor Mediano Mercado (EMV): {item.estimated_market_value:,.2f} €"]},
                    {"tag": "p", "children": [f"Rango Venta Rápida: {item.market_price_min:,.2f} € - {item.market_price_max:,.2f} €"]}
                ])
                if item.description:
                    content_nodes.append({"tag": "p", "children": [f"Descripción: {item.description}"]})
            content_nodes.append({"tag": "hr"})

        # 4. PDF Court Edict Audit & Risks
        if auction.pdf_analysis:
            pdf = auction.pdf_analysis
            content_nodes.extend([
                {"tag": "h3", "children": ["📄 Auditoría de Documentos PDF & Peritaje Judicial"]},
                {"tag": "p", "children": [f"Tipo de Documento: {pdf.document_type}"]},
                {"tag": "p", "children": [f"Estado Físico Peritado: {pdf.asset_condition_score} | Estado Operativo: {pdf.operational_status}"]}
            ])

            if pdf.identified_defects_and_liabilities:
                content_nodes.append({"tag": "h4", "children": ["⚠️ Defectos e Incidencias Identificados:"]})
                defects_list = [{"tag": "li", "children": [d]} for d in pdf.identified_defects_and_liabilities]
                content_nodes.append({"tag": "ul", "children": defects_list})

            if pdf.key_risk_factors:
                content_nodes.append({"tag": "h4", "children": ["⚡ Factores de Riesgo:"]})
                risks_list = [{"tag": "li", "children": [r]} for r in pdf.key_risk_factors]
                content_nodes.append({"tag": "ul", "children": risks_list})

        try:
            with httpx.Client(timeout=10) as client:
                resp = client.post(
                    "https://api.telegra.ph/createPage",
                    data={
                        "access_token": token,
                        "title": f"Ficha Subasta [{portal_name}] {auction.auction_id}",
                        "author_name": f"Auction Tracker Pro • {portal_name}",
                        "content": json.dumps(content_nodes),
                        "return_content": False
                    }
                )
                if resp.status_code == 200:
                    data = resp.json()
                    page_url = data.get("result", {}).get("url")
                    logger.info(f"Generated Telegraph Instant View URL for {auction.auction_id}: {page_url}")
                    return page_url
        except Exception as e:
            logger.error(f"Failed to create Telegraph page for auction {auction.auction_id}: {e}")

        return None
