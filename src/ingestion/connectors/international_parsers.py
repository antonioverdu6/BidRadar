"""International Auction Parsers.

HTML parsing and data normalization for German (zoll-auktion.de) and French (encheres-domaines.gouv.fr)
auction portals into standardized dictionary contracts.
"""

from datetime import datetime
import logging
import re
from typing import Any, Dict, List, Optional
from selectolax.lexbor import LexborHTMLParser

from src.utils.text_cleaner import clean_html_text

logger = logging.getLogger(__name__)


class ZollParser:
    """Parser for German Federal Customs auction portal (zoll-auktion.de)."""

    DEFAULT_BASE_URL: str = "https://www.zoll-auktion.de"

    @classmethod
    def parse_item_list(
        cls, html: str, base_url: str = DEFAULT_BASE_URL
    ) -> List[Dict[str, Any]]:
        """Parses an item listing page HTML and returns standardized item contracts."""
        if not html or not html.strip():
            return []

        parser = LexborHTMLParser(html)
        items: List[Dict[str, Any]] = []

        # Find item containers or listing nodes
        containers = parser.css(
            ".auktion-item, .item-listing, .list-group-item, article.item, "
            "div.auction-card, tr.auktion-row, div.box-item, div.card, .item, .produkt-box"
        )
        if not containers:
            containers = parser.css("a[href*='auktion'], a[href*='item']")

        seen_urls: set[str] = set()

        for idx, container in enumerate(containers, start=1):
            try:
                # 1. Extract link & URL
                link_node = (
                    container
                    if container.tag == "a" and container.attributes.get("href")
                    else container.css_first("a[href]")
                )
                href = link_node.attributes.get("href", "") if link_node else ""
                if not href:
                    continue

                full_url = href if href.startswith("http") else f"{base_url.rstrip('/')}/{href.lstrip('/')}"
                if full_url in seen_urls:
                    continue
                seen_urls.add(full_url)

                # 2. Extract Title
                title_node = container.css_first(
                    ".title, .artikel-titel, h2, h3, h4, .heading, a.title-link"
                )
                if not title_node and link_node:
                    title_node = link_node

                raw_title = title_node.text(strip=True) if title_node else f"Zoll Auktion Lot {idx}"
                title = clean_html_text(raw_title, max_length=200)
                if not title:
                    title = f"Zoll Auktion Lot {idx}"

                # Extract container full text for field extraction
                container_text = container.text(strip=True)

                # 3. Valuation Amount (Schätzwert / UVP / Wert)
                val_node = container.css_first(".schaetzwert, .uvp, .wert, .valuation")
                val_text = val_node.text(strip=True) if val_node else container_text
                valuation_amount = cls._extract_tagged_currency(
                    val_text, ["schätzwert", "uvp", "wert", "schätzpreis"]
                )

                # 4. Minimum Bid / Current Bid (Mindestgebot / Startpreis / Aktuelles Gebot)
                bid_node = container.css_first(".mindestgebot, .startpreis, .gebot, .price, .preis")
                bid_text = bid_node.text(strip=True) if bid_node else container_text
                minimum_bid = cls._extract_tagged_currency(
                    bid_text, ["mindestgebot", "startpreis", "aktuelles gebot", "gebot", "preis"]
                )

                # Fallback between valuation and minimum bid if one is missing
                if valuation_amount == 0.0 and minimum_bid > 0.0:
                    valuation_amount = minimum_bid
                elif minimum_bid == 0.0 and valuation_amount > 0.0:
                    minimum_bid = valuation_amount

                # 5. End Date (Auktionsende / Restzeit)
                date_node = container.css_first(".auktionsende, .ende-datum, .end-date, time")
                date_text = date_node.text(strip=True) if date_node else container_text
                end_date = cls.parse_german_date(date_text)

                # 6. Auction ID
                auction_id = cls._extract_auction_id(full_url, container_text, idx)

                item = {
                    "title": title,
                    "valuation_amount": valuation_amount,
                    "minimum_bid": minimum_bid,
                    "end_date": end_date,
                    "url": full_url,
                    "auction_id": auction_id,
                    "currency": "EUR",
                }
                items.append(item)
            except Exception as e:
                logger.warning(f"Error parsing Zoll auction listing item #{idx}: {e}")
                continue

        return items

    @classmethod
    def parse_item_detail(cls, html: str, url: str = "") -> Dict[str, Any]:
        """Parses a single Zoll item detail HTML page into a standardized contract."""
        if not html or not html.strip():
            return {
                "title": "Unknown Zoll Auction",
                "valuation_amount": 0.0,
                "minimum_bid": 0.0,
                "end_date": None,
                "url": url,
            }

        parser = LexborHTMLParser(html)
        full_text = parser.text(strip=True)

        # Title
        title_node = parser.css_first("h1, .detail-title, .artikel-bezeichnung, .title, title")
        title_text = title_node.text(strip=True) if title_node else "Zoll Auktion"
        title = clean_html_text(title_text, max_length=200)

        # Description
        desc_node = parser.css_first(
            ".description, #beschreibung, .detail-text, .artikel-beschreibung, div.content"
        )
        desc_raw = desc_node.text(strip=True) if desc_node else full_text
        description = clean_html_text(desc_raw, max_length=1500)

        # Values
        valuation_amount = 0.0
        minimum_bid = 0.0
        end_date: Optional[datetime] = None
        location = ""
        auction_id = cls._extract_auction_id(url, full_text, 1)

        # Table rows or key-value pairs
        for row in parser.css("tr, div.row, dl"):
            row_text = row.text(strip=True).lower()
            if "schätzwert" in row_text or "uvp" in row_text or "wert" in row_text:
                val = cls.clean_german_currency(row.text(strip=True))
                if val > 0:
                    valuation_amount = val
            if "mindestgebot" in row_text or "startpreis" in row_text or "gebot" in row_text:
                bid = cls.clean_german_currency(row.text(strip=True))
                if bid > 0:
                    minimum_bid = bid
            if "auktionsende" in row_text or "endet am" in row_text:
                dt = cls.parse_german_date(row.text(strip=True))
                if dt:
                    end_date = dt
            if "standort" in row_text or "plz" in row_text or "ort" in row_text:
                location = clean_html_text(row.text(strip=True), max_length=100)

        if valuation_amount == 0.0:
            valuation_amount = cls._extract_tagged_currency(
                full_text, ["schätzwert", "uvp", "wert"]
            )
        if minimum_bid == 0.0:
            minimum_bid = cls._extract_tagged_currency(
                full_text, ["mindestgebot", "startpreis", "gebot"]
            )

        if valuation_amount == 0.0 and minimum_bid > 0.0:
            valuation_amount = minimum_bid
        elif minimum_bid == 0.0 and valuation_amount > 0.0:
            minimum_bid = valuation_amount

        if not end_date:
            end_date = cls.parse_german_date(full_text)

        return {
            "title": title,
            "valuation_amount": valuation_amount,
            "minimum_bid": minimum_bid,
            "end_date": end_date,
            "url": url,
            "auction_id": auction_id,
            "description": description,
            "location": location,
            "currency": "EUR",
        }

    @staticmethod
    def clean_german_currency(value_str: str) -> float:
        """Converts German currency string (e.g., '1.250,50 €', '1250,50 EUR', '500 €') to float."""
        if not value_str:
            return 0.0
        cleaned = (
            value_str.replace("EUR", "")
            .replace("Euro", "")
            .replace("€", "")
            .replace("\xa0", "")
            .strip()
        )
        match = re.search(r"(\d+(?:\.\d{3})*(?:,\d+)?)", cleaned)
        if not match:
            # Try simple decimal or integer
            match = re.search(r"(\d+(?:[,\.]\d+)?)", cleaned)
            if not match:
                return 0.0
            raw = match.group(1).replace(",", ".")
            try:
                return float(raw)
            except ValueError:
                return 0.0

        num_str = match.group(1).replace(".", "").replace(",", ".")
        try:
            return float(num_str)
        except ValueError:
            return 0.0

    @staticmethod
    def parse_german_date(date_str: str) -> Optional[datetime]:
        """Parses German date strings into python datetime objects."""
        if not date_str:
            return None

        clean = date_str.replace("Uhr", "").replace("uhr", "").replace(",", " ").strip()
        clean = re.sub(r"\s+", " ", clean)

        # ISO format check
        if "T" in clean or (len(clean) >= 10 and clean[4] == "-" and clean[7] == "-"):
            try:
                return datetime.fromisoformat(clean.replace("Z", "+00:00"))
            except ValueError:
                pass

        german_months = {
            "jan": 1, "januar": 1,
            "feb": 2, "februar": 2,
            "mär": 3, "mrz": 3, "märz": 3, "maerz": 3,
            "apr": 4, "april": 4,
            "mai": 5,
            "jun": 6, "juni": 6,
            "jul": 7, "juli": 7,
            "aug": 8, "august": 8,
            "sep": 9, "sept": 9, "september": 9,
            "okt": 10, "oktober": 10,
            "nov": 11, "november": 11,
            "dez": 12, "dezember": 12,
        }

        # Match numeric DD.MM.YYYY HH:MM:SS or DD.MM.YYYY HH:MM or DD.MM.YYYY
        match_num = re.search(
            r"(\d{1,2})\.(\d{1,2})\.(\d{4})(?:\s+(\d{1,2}):(\d{2})(?::(\d{2}))?)?", clean
        )
        if match_num:
            day, month, year = int(match_num.group(1)), int(match_num.group(2)), int(match_num.group(3))
            hour = int(match_num.group(4)) if match_num.group(4) else 0
            minute = int(match_num.group(5)) if match_num.group(5) else 0
            second = int(match_num.group(6)) if match_num.group(6) else 0
            try:
                return datetime(year, month, day, hour, minute, second)
            except ValueError:
                return None

        # Match named month: e.g. 15. Okt 2026 18:00
        match_text = re.search(
            r"(\d{1,2})\.\s*([a-zA-ZäöüÄÖÜ]+)\.?\s+(\d{4})(?:\s+(\d{1,2}):(\d{2}))?", clean
        )
        if match_text:
            day = int(match_text.group(1))
            month_name = match_text.group(2).lower()
            year = int(match_text.group(3))
            hour = int(match_text.group(4)) if match_text.group(4) else 0
            minute = int(match_text.group(5)) if match_text.group(5) else 0
            month = german_months.get(month_name)
            if month:
                try:
                    return datetime(year, month, day, hour, minute)
                except ValueError:
                    return None

        return None

    @classmethod
    def _extract_tagged_currency(cls, text: str, keywords: List[str]) -> float:
        """Extracts currency value near specific German keywords."""
        if not text:
            return 0.0
        for kw in keywords:
            pattern = re.compile(
                rf"{kw}[^\d]*(\d+(?:\.\d{{3}})*(?:,\d+)?)\s*(?:€|EUR|Euro)?", re.IGNORECASE
            )
            match = pattern.search(text)
            if match:
                val = cls.clean_german_currency(match.group(1))
                if val > 0:
                    return val
        return 0.0

    @staticmethod
    def _extract_auction_id(url: str, text: str, fallback_idx: int) -> str:
        """Extracts unique Zoll auction ID from URL or text."""
        id_match = re.search(r"auktion[s]?[-_]?id[=\/:]\s*(\d+|\w+)", text, re.IGNORECASE)
        if id_match:
            return f"ZOLL-{id_match.group(1)}"

        url_match = re.search(r"(\d{5,10})", url)
        if url_match:
            return f"ZOLL-{url_match.group(1)}"

        return f"ZOLL-{fallback_idx}"


class EncheresParser:
    """Parser for French State & Judicial auction portal (encheres-domaines.gouv.fr)."""

    DEFAULT_BASE_URL: str = "https://www.encheres-domaines.gouv.fr"

    @classmethod
    def parse_item_list(
        cls, html: str, base_url: str = DEFAULT_BASE_URL
    ) -> List[Dict[str, Any]]:
        """Parses an item listing page HTML and returns standardized item contracts."""
        if not html or not html.strip():
            return []

        parser = LexborHTMLParser(html)
        items: List[Dict[str, Any]] = []

        containers = parser.css(
            ".bien-card, .card-bien, .vente-item, .listing-item, article.bien, "
            "div.views-row, div.card, tr.bien-row, .lot-item, .bien"
        )
        if not containers:
            containers = parser.css("a[href*='/bien/'], a[href*='/vente/'], a[href*='/hermes/']")

        seen_urls: set[str] = set()

        for idx, container in enumerate(containers, start=1):
            try:
                # 1. Extract link & URL
                link_node = (
                    container
                    if container.tag == "a" and container.attributes.get("href")
                    else container.css_first("a[href]")
                )
                href = link_node.attributes.get("href", "") if link_node else ""
                if not href:
                    continue

                full_url = href if href.startswith("http") else f"{base_url.rstrip('/')}/{href.lstrip('/')}"
                if full_url in seen_urls:
                    continue
                seen_urls.add(full_url)

                # 2. Extract Title
                title_node = container.css_first(
                    ".card-title, .bien-title, .title, h2, h3, h4, a.bien-link"
                )
                if not title_node and link_node:
                    title_node = link_node

                raw_title = title_node.text(strip=True) if title_node else f"Enchères Domaines Lot {idx}"
                title = clean_html_text(raw_title, max_length=200)
                if not title:
                    title = f"Enchères Domaines Lot {idx}"

                container_text = container.text(strip=True)

                # 3. Valuation Amount (Estimation / Valeur estimée)
                val_node = container.css_first(".estimation, .valeur, .valeur-estimee")
                val_text = val_node.text(strip=True) if val_node else container_text
                valuation_amount = cls._extract_tagged_currency(
                    val_text, ["estimation", "valeur estimée", "valeur", "estimé à"]
                )

                # 4. Minimum Bid (Mise à prix / Première enchère / Offre minimale)
                bid_node = container.css_first(".mise-a-prix, .prix-depart, .price, .enchere-minimale")
                bid_text = bid_node.text(strip=True) if bid_node else container_text
                minimum_bid = cls._extract_tagged_currency(
                    bid_text, ["mise à prix", "première enchère", "offre minimale", "enchère actuelle", "prix"]
                )

                if valuation_amount == 0.0 and minimum_bid > 0.0:
                    valuation_amount = minimum_bid
                elif minimum_bid == 0.0 and valuation_amount > 0.0:
                    minimum_bid = valuation_amount

                # 5. End Date (Fin de la vente / Clôture)
                date_node = container.css_first(".date-fin, .cloture, .fin-vente, time")
                date_text = date_node.text(strip=True) if date_node else container_text
                end_date = cls.parse_french_date(date_text)

                # 6. Auction ID
                auction_id = cls._extract_auction_id(full_url, container_text, idx)

                item = {
                    "title": title,
                    "valuation_amount": valuation_amount,
                    "minimum_bid": minimum_bid,
                    "end_date": end_date,
                    "url": full_url,
                    "auction_id": auction_id,
                    "currency": "EUR",
                }
                items.append(item)
            except Exception as e:
                logger.warning(f"Error parsing Enchères Domaines item #{idx}: {e}")
                continue

        return items

    @classmethod
    def parse_item_detail(cls, html: str, url: str = "") -> Dict[str, Any]:
        """Parses a single French Enchères Domaines item detail HTML page into a standardized contract."""
        if not html or not html.strip():
            return {
                "title": "Unknown French Auction",
                "valuation_amount": 0.0,
                "minimum_bid": 0.0,
                "end_date": None,
                "url": url,
            }

        parser = LexborHTMLParser(html)
        full_text = parser.text(strip=True)

        # Title
        title_node = parser.css_first("h1, .detail-title, .bien-title, .title, title")
        title_text = title_node.text(strip=True) if title_node else "Enchères Domaines"
        title = clean_html_text(title_text, max_length=200)

        # Description
        desc_node = parser.css_first(
            ".description, .descriptif, #description, .content-bien, div.content"
        )
        desc_raw = desc_node.text(strip=True) if desc_node else full_text
        description = clean_html_text(desc_raw, max_length=1500)

        # Values
        valuation_amount = 0.0
        minimum_bid = 0.0
        end_date: Optional[datetime] = None
        location = ""
        auction_id = cls._extract_auction_id(url, full_text, 1)

        # Table rows or list entries
        for row in parser.css("tr, div.row, dl"):
            row_text = row.text(strip=True).lower()
            if "estimation" in row_text or "valeur" in row_text:
                val = cls.clean_french_currency(row.text(strip=True))
                if val > 0:
                    valuation_amount = val
            if "mise à prix" in row_text or "première enchère" in row_text or "prix" in row_text:
                bid = cls.clean_french_currency(row.text(strip=True))
                if bid > 0:
                    minimum_bid = bid
            if "fin de" in row_text or "clôture" in row_text or "date limit" in row_text:
                dt = cls.parse_french_date(row.text(strip=True))
                if dt:
                    end_date = dt
            if "lieu" in row_text or "département" in row_text or "ville" in row_text:
                location = clean_html_text(row.text(strip=True), max_length=100)

        if valuation_amount == 0.0:
            valuation_amount = cls._extract_tagged_currency(
                full_text, ["estimation", "valeur estimée", "valeur"]
            )
        if minimum_bid == 0.0:
            minimum_bid = cls._extract_tagged_currency(
                full_text, ["mise à prix", "première enchère", "offre minimale"]
            )

        if valuation_amount == 0.0 and minimum_bid > 0.0:
            valuation_amount = minimum_bid
        elif minimum_bid == 0.0 and valuation_amount > 0.0:
            minimum_bid = valuation_amount

        if not end_date:
            end_date = cls.parse_french_date(full_text)

        return {
            "title": title,
            "valuation_amount": valuation_amount,
            "minimum_bid": minimum_bid,
            "end_date": end_date,
            "url": url,
            "auction_id": auction_id,
            "description": description,
            "location": location,
            "currency": "EUR",
        }

    @staticmethod
    def clean_french_currency(value_str: str) -> float:
        """Converts French currency string (e.g., '1 250,50 €', '1.250,50 EUR', '500 €') to float."""
        if not value_str:
            return 0.0
        cleaned = (
            value_str.replace("EUR", "")
            .replace("Euros", "")
            .replace("€", "")
            .replace("\xa0", " ")
            .strip()
        )
        match = re.search(r"(\d+(?:[\s\.]\d{3})*(?:,\d+)?)", cleaned)
        if not match:
            match = re.search(r"(\d+(?:[,\.]\d+)?)", cleaned)
            if not match:
                return 0.0
            raw = match.group(1).replace(",", ".")
            try:
                return float(raw)
            except ValueError:
                return 0.0

        raw_num = (
            match.group(1)
            .replace(" ", "")
            .replace("\xa0", "")
            .replace(".", "")
            .replace(",", ".")
        )
        try:
            return float(raw_num)
        except ValueError:
            return 0.0

    @staticmethod
    def parse_french_date(date_str: str) -> Optional[datetime]:
        """Parses French date strings into python datetime objects."""
        if not date_str:
            return None

        clean = (
            date_str.replace("à", " ")
            .replace("h", ":")
            .replace("H", ":")
            .replace(",", " ")
            .strip()
        )
        clean = re.sub(r"\s+", " ", clean)

        # ISO format check
        if "T" in clean or (len(clean) >= 10 and clean[4] == "-" and clean[7] == "-"):
            try:
                return datetime.fromisoformat(clean.replace("Z", "+00:00"))
            except ValueError:
                pass

        french_months = {
            "janv": 1, "janvier": 1,
            "févr": 2, "fevr": 2, "février": 2, "fevrier": 2,
            "mars": 3, "mar": 3,
            "avr": 4, "avril": 4,
            "mai": 5,
            "juin": 6,
            "juil": 7, "juillet": 7,
            "août": 8, "aout": 8,
            "sept": 9, "septembre": 9,
            "oct": 10, "octobre": 10,
            "nov": 11, "novembre": 11,
            "déc": 12, "dec": 12, "décembre": 12, "decembre": 12,
        }

        # Match numeric DD/MM/YYYY HH:MM:SS or DD/MM/YYYY HH:MM
        match_num = re.search(
            r"(\d{1,2})[\/\.-](\d{1,2})[\/\.-](\d{4})(?:\s+(\d{1,2}):(\d{2})(?::(\d{2}))?)?", clean
        )
        if match_num:
            day, month, year = int(match_num.group(1)), int(match_num.group(2)), int(match_num.group(3))
            hour = int(match_num.group(4)) if match_num.group(4) else 0
            minute = int(match_num.group(5)) if match_num.group(5) else 0
            second = int(match_num.group(6)) if match_num.group(6) else 0
            try:
                return datetime(year, month, day, hour, minute, second)
            except ValueError:
                return None

        # Match named month: e.g. 15 oct 2026 18:00
        match_text = re.search(
            r"(\d{1,2})\s+([a-zA-ZéèûA-ZÉÈÛ]+)\.?\s+(\d{4})(?:\s+(\d{1,2}):(\d{2}))?", clean
        )
        if match_text:
            day = int(match_text.group(1))
            month_name = match_text.group(2).lower()
            year = int(match_text.group(3))
            hour = int(match_text.group(4)) if match_text.group(4) else 0
            minute = int(match_text.group(5)) if match_text.group(5) else 0
            month = french_months.get(month_name)
            if month:
                try:
                    return datetime(year, month, day, hour, minute)
                except ValueError:
                    return None

        return None

    @classmethod
    def _extract_tagged_currency(cls, text: str, keywords: List[str]) -> float:
        """Extracts currency value near specific French keywords."""
        if not text:
            return 0.0
        for kw in keywords:
            pattern = re.compile(
                rf"{kw}[^\d]*(\d+(?:[\s\.]\d{{3}})*(?:,\d+)?)\s*(?:€|EUR|Euros)?", re.IGNORECASE
            )
            match = pattern.search(text)
            if match:
                val = cls.clean_french_currency(match.group(1))
                if val > 0:
                    return val
        return 0.0

    @staticmethod
    def _extract_auction_id(url: str, text: str, fallback_idx: int) -> str:
        """Extracts unique French auction ID from URL or text."""
        id_match = re.search(r"(?:bien|lot|ref|reference)[-_:]?\s*(\d+|\w+)", text, re.IGNORECASE)
        if id_match:
            return f"ENCHERES-{id_match.group(1)}"

        url_match = re.search(r"(\d{5,10})", url)
        if url_match:
            return f"ENCHERES-{url_match.group(1)}"

        return f"ENCHERES-{fallback_idx}"
