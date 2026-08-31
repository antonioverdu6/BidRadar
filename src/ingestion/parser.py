from selectolax.lexbor import LexborHTMLParser
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional
import re

logger = logging.getLogger(__name__)

class BoeParser:
    @staticmethod
    def parse_auction_list(html: str) -> List[Dict[str, str]]:
        """Parses the search results page to get auction IDs and URLs."""
        parser = LexborHTMLParser(html)
        auctions = []
        seen_ids = set()
        
        for row in parser.css(".resultado-busqueda"):
            link_node = row.css_first("a[href*='idSub=']")
            if link_node:
                href = link_node.attributes.get("href", "")
                auction_id_match = re.search(r"idSub=([^&]+)", href)
                if auction_id_match:
                    auction_id = auction_id_match.group(1)
                    if auction_id not in seen_ids:
                        seen_ids.add(auction_id)
                        auctions.append({
                            "auction_id": auction_id,
                            "url": href
                        })
        
        return auctions

    @staticmethod
    def extract_bienes_url(html: str) -> Optional[str]:
        """Extracts the URL for the 'Bienes' (Items) tab (ver=3) from auction detail page HTML."""
        parser = LexborHTMLParser(html)
        bienes_node = parser.css_first("a[href*='ver=3']")
        if bienes_node:
            return bienes_node.attributes.get("href")
        return None

    @staticmethod
    def extract_documentos_url(html: str) -> Optional[str]:
        """Extracts the URL for the 'Documentos' (Attachments) tab (ver=4) if present."""
        parser = LexborHTMLParser(html)
        docs_node = parser.css_first("a[href*='ver=4']")
        if docs_node:
            return docs_node.attributes.get("href")
        return None

    @staticmethod
    def extract_pdf_links(html: str) -> List[str]:
        """Extracts direct PDF download links from an HTML document."""
        parser = LexborHTMLParser(html)
        links = []
        for a in parser.css("a[href]"):
            href = a.attributes.get("href", "")
            if ".pdf" in href.lower() or "iddoc=" in href.lower() or "verdocumento" in href.lower():
                links.append(href)
        return list(set(links))

    @staticmethod
    def extract_next_page_url(html: str) -> Optional[str]:
        """Extracts the URL for the next search results page if available."""
        parser = LexborHTMLParser(html)
        for a in parser.css("a[href*='accion=Mas']"):
            text = a.text().strip().lower()
            if "siguiente" in text or "sig" in text:
                return a.attributes.get("href")
        return None



    @staticmethod
    def parse_auction_detail(html: str) -> Dict[str, Any]:
        """Parses the 'General Information' tab of an auction."""
        parser = LexborHTMLParser(html)
        data = {}
        
        # BOE detail pages use <table> and <tr> for labels and values
        # We look for specific labels in <th> or <td> and get the corresponding value
        for row in parser.css("tr"):
            header = row.css_first("th")
            value_node = row.css_first("td")
            
            if header and value_node:
                label = header.text().strip().lower()
                value = value_node.text().strip()
                
                if "valor subasta" in label:
                    data["valuation_amount"] = BoeParser._clean_currency(value)
                elif "importe del depósito" in label:
                    data["deposit_amount"] = BoeParser._clean_currency(value)
                elif "cantidad reclamada" in label:
                    data["claim_amount"] = BoeParser._clean_currency(value)
                elif "puja mínima" in label:
                    data["minimum_bid"] = BoeParser._clean_currency(value)
                elif "identificador" in label:
                    data["auction_id"] = value
                elif "estado" in label:
                    data["status"] = value
                elif "fecha de inicio" in label:
                    data["start_date"] = BoeParser._parse_date(value)
                elif "fecha de conclusión" in label or "fecha de fin" in label:
                    data["end_date"] = BoeParser._parse_date(value)

        return data

    @staticmethod
    def _parse_date(value: str) -> Optional[datetime]:
        """Parses BOE date format like '19-03-2016 00:00:00 CET' to datetime."""
        if not value:
            return None
        clean = value.replace("CET", "").replace("CEST", "").strip()
        try:
            from datetime import datetime
            return datetime.strptime(clean[:19], "%d-%m-%Y %H:%M:%S")
        except ValueError:
            return None


    @staticmethod
    def parse_items_description(html: str) -> str:
        """Parses the 'Bienes' (Items) tab to get the full description."""
        parser = LexborHTMLParser(html)
        # Typically the description is in a div or table in the 'Bienes' tab
        description_node = parser.css_first("div.bloque") or parser.css_first("table")
        return description_node.text().strip() if description_node else ""

    @staticmethod
    def _clean_currency(value: str) -> float:
        """Converts currency string like '1.234,56 €' to float 1234.56."""
        if not value:
            return 0.0
        # Remove currency symbols and spaces, replace thousands separator, and change decimal comma to dot
        clean_val = value.replace("€", "").replace(" ", "").replace(".", "").replace(",", ".")
        try:
            return float(clean_val)
        except ValueError:
            return 0.0
