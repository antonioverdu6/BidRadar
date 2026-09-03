"""European Auction Connectors and HTML Parsers.

Provides scrapers and HTML parsers for:
- German Federal Customs Auctions (Zoll-Auktion - zoll-auktion.de): ZollClient & ZollParser
- French State & Judicial Auctions (Enchères Domaines - encheres-domaines.gouv.fr): EncheresPubliquesClient & EncheresParser
"""

from datetime import datetime
import logging
import re
from typing import Any, Dict, List, Optional
from httpx import AsyncClient
from selectolax.lexbor import LexborHTMLParser

from src.ingestion.international.base_global_client import BaseGlobalClient
from src.utils.text_cleaner import clean_html_text

logger = logging.getLogger(__name__)


class ZollParser:
    """HTML Parser for German Federal Customs Auctions (zoll-auktion.de)."""

    DEFAULT_BASE_URL: str = "https://www.zoll-auktion.de"

    @classmethod
    def parse_auction_list(
        cls, html_content: str, base_url: str = DEFAULT_BASE_URL
    ) -> List[Dict[str, Any]]:
        """Parses German Customs auction listing page HTML into standardized dictionaries."""
        if not html_content or not html_content.strip():
            return []

        parser = LexborHTMLParser(html_content)
        results: List[Dict[str, Any]] = []

        containers = parser.css(
            "div.artikel, div.item, tr.row, .auktion-item, .item-listing, "
            "article.item, div.auction-card, tr.auktion-row, div.box-item, div.card, .produkt-box"
        )
        if not containers:
            containers = parser.css("a[href*='auktion'], a[href*='item']")

        seen_urls: set[str] = set()

        for idx, item_node in enumerate(containers, start=1):
            try:
                link_node = (
                    item_node
                    if item_node.tag == "a" and item_node.attributes.get("href")
                    else item_node.css_first("a.title, a.heading, .titel a, a[href]")
                )
                href = link_node.attributes.get("href", "") if link_node else ""
                if not href:
                    continue

                full_url = href if href.startswith("http") else f"{base_url.rstrip('/')}/{href.lstrip('/')}"
                if full_url in seen_urls:
                    continue
                seen_urls.add(full_url)

                title_node = item_node.css_first("a.title, a.heading, .titel a, .title, .artikel-titel, h2, h3, h4")
                if not title_node and link_node:
                    title_node = link_node

                raw_title = title_node.text(strip=True) if title_node else f"Zoll Auktion Lot {idx}"
                title = clean_html_text(raw_title, max_length=200)
                if not title:
                    title = f"Zoll Auktion Lot {idx}"

                container_text = item_node.text(strip=True)

                price_node = item_node.css_first(".betrag, .preis, .price, .mindestgebot, .startpreis, .gebot")
                price_str = price_node.text(strip=True) if price_node else container_text
                starting_bid = cls.clean_german_currency(price_str)

                val_node = item_node.css_first(".schaetzwert, .uvp, .wert, .valuation")
                val_str = val_node.text(strip=True) if val_node else container_text
                valuation_amount = cls._extract_tagged_currency(val_str, ["schätzwert", "uvp", "wert", "schätzpreis"])
                if valuation_amount == 0.0:
                    valuation_amount = starting_bid

                date_node = item_node.css_first(".auktionsende, .ende-datum, .end-date, time")
                date_str = date_node.text(strip=True) if date_node else container_text
                end_date = cls.parse_german_date(date_str)

                auction_id = cls._extract_auction_id(full_url, container_text, idx)

                results.append({
                    "auction_id": auction_id,
                    "title": title,
                    "url": full_url,
                    "starting_bid": starting_bid,
                    "minimum_bid": starting_bid,
                    "valuation_amount": valuation_amount,
                    "end_date": end_date,
                    "country": "DE",
                    "currency": "EUR",
                })
            except Exception as e:
                logger.warning(f"Error parsing Zoll auction item #{idx}: {e}")
                continue

        return results

    parse_item_list = parse_auction_list

    @classmethod
    def parse_auction_detail(cls, html_content: str, url: str = "") -> Dict[str, Any]:
        """Parses a German Customs auction detail HTML page into a standardized dictionary."""
        if not html_content or not html_content.strip():
            return {
                "title": "Unknown Zoll Auction",
                "valuation_amount": 0.0,
                "starting_bid": 0.0,
                "minimum_bid": 0.0,
                "end_date": None,
                "url": url,
                "auction_id": "ZOLL-0",
                "country": "DE",
                "currency": "EUR",
            }

        parser = LexborHTMLParser(html_content)
        full_text = parser.text(strip=True)

        title_node = parser.css_first("h1, .detail-title, .artikel-bezeichnung, .title, title")
        title_text = title_node.text(strip=True) if title_node else "Zoll Auktion"
        title = clean_html_text(title_text, max_length=200)

        desc_node = parser.css_first(".description, #beschreibung, .detail-text, .artikel-beschreibung, div.content")
        desc_raw = desc_node.text(strip=True) if desc_node else full_text
        description = clean_html_text(desc_raw, max_length=1500)

        valuation_amount = 0.0
        starting_bid = 0.0
        end_date: Optional[datetime] = None
        location = ""
        auction_id = cls._extract_auction_id(url, full_text, 1)

        for row in parser.css("tr, div.row, dl"):
            row_text = row.text(strip=True).lower()
            if "schätzwert" in row_text or "uvp" in row_text or "wert" in row_text:
                val = cls.clean_german_currency(row.text(strip=True))
                if val > 0:
                    valuation_amount = val
            if "mindestgebot" in row_text or "startpreis" in row_text or "gebot" in row_text:
                bid = cls.clean_german_currency(row.text(strip=True))
                if bid > 0:
                    starting_bid = bid
            if "auktionsende" in row_text or "endet am" in row_text:
                dt = cls.parse_german_date(row.text(strip=True))
                if dt:
                    end_date = dt
            if "standort" in row_text or "plz" in row_text or "ort" in row_text:
                location = clean_html_text(row.text(strip=True), max_length=100)

        if valuation_amount == 0.0:
            valuation_amount = cls._extract_tagged_currency(full_text, ["schätzwert", "uvp", "wert"])
        if starting_bid == 0.0:
            starting_bid = cls._extract_tagged_currency(full_text, ["mindestgebot", "startpreis", "gebot"])

        if valuation_amount == 0.0 and starting_bid > 0.0:
            valuation_amount = starting_bid
        elif starting_bid == 0.0 and valuation_amount > 0.0:
            starting_bid = valuation_amount

        if not end_date:
            end_date = cls.parse_german_date(full_text)

        return {
            "auction_id": auction_id,
            "title": title,
            "description": description,
            "starting_bid": starting_bid,
            "minimum_bid": starting_bid,
            "valuation_amount": valuation_amount,
            "end_date": end_date,
            "url": url,
            "location": location,
            "country": "DE",
            "currency": "EUR",
        }

    parse_item_detail = parse_auction_detail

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
    """HTML Parser for French State & Judicial Auctions (encheres-domaines.gouv.fr)."""

    DEFAULT_BASE_URL: str = "https://www.encheres-domaines.gouv.fr"

    @classmethod
    def parse_auction_list(
        cls, html_content: str, base_url: str = DEFAULT_BASE_URL
    ) -> List[Dict[str, Any]]:
        """Parses French Judicial Auctions list HTML into standardized dictionaries."""
        if not html_content or not html_content.strip():
            return []

        parser = LexborHTMLParser(html_content)
        results: List[Dict[str, Any]] = []

        containers = parser.css(
            "div.fiche-bien, div.card, tr.line, .bien-card, .card-bien, "
            ".vente-item, .listing-item, article.bien, div.views-row, tr.bien-row, .lot-item, .bien"
        )
        if not containers:
            containers = parser.css("a[href*='/bien/'], a[href*='/vente/'], a[href*='/hermes/'], a[href*='/item/']")

        seen_urls: set[str] = set()

        for idx, item_node in enumerate(containers, start=1):
            try:
                link_node = (
                    item_node
                    if item_node.tag == "a" and item_node.attributes.get("href")
                    else item_node.css_first("h2.title a, a.title-link, .libelle a, .card-title a, a.bien-link, a[href]")
                )
                href = link_node.attributes.get("href", "") if link_node else ""
                if not href:
                    continue

                full_url = href if href.startswith("http") else f"{base_url.rstrip('/')}/{href.lstrip('/')}"
                if full_url in seen_urls:
                    continue
                seen_urls.add(full_url)

                title_node = item_node.css_first("h2.title, a.title-link, .libelle a, .card-title, .bien-title, .title, h2, h3, h4")
                if not title_node and link_node:
                    title_node = link_node

                raw_title = title_node.text(strip=True) if title_node else f"Enchères Domaines Lot {idx}"
                title = clean_html_text(raw_title, max_length=200)
                if not title:
                    title = f"Enchères Domaines Lot {idx}"

                container_text = item_node.text(strip=True)

                price_node = item_node.css_first(".mise-a-prix, .prix, .price, .prix-depart, .enchere-minimale")
                price_str = price_node.text(strip=True) if price_node else container_text
                starting_bid = cls.clean_french_currency(price_str)

                val_node = item_node.css_first(".estimation, .valeur, .valeur-estimee")
                val_str = val_node.text(strip=True) if val_node else container_text
                valuation_amount = cls._extract_tagged_currency(val_str, ["estimation", "valeur estimée", "valeur", "estimé à"])
                if valuation_amount == 0.0:
                    valuation_amount = starting_bid

                date_node = item_node.css_first(".date-fin, .cloture, .fin-vente, time")
                date_str = date_node.text(strip=True) if date_node else container_text
                end_date = cls.parse_french_date(date_str)

                auction_id = cls._extract_auction_id(full_url, container_text, idx)

                results.append({
                    "auction_id": auction_id,
                    "title": title,
                    "url": full_url,
                    "starting_bid": starting_bid,
                    "minimum_bid": starting_bid,
                    "valuation_amount": valuation_amount,
                    "end_date": end_date,
                    "country": "FR",
                    "currency": "EUR",
                })
            except Exception as e:
                logger.warning(f"Error parsing French auction item #{idx}: {e}")
                continue

        return results

    parse_item_list = parse_auction_list

    @classmethod
    def parse_auction_detail(cls, html_content: str, url: str = "") -> Dict[str, Any]:
        """Parses a French Enchères Domaines auction detail HTML page into a standardized dictionary."""
        if not html_content or not html_content.strip():
            return {
                "title": "Unknown French Auction",
                "valuation_amount": 0.0,
                "starting_bid": 0.0,
                "minimum_bid": 0.0,
                "end_date": None,
                "url": url,
                "auction_id": "ENCHERES-0",
                "country": "FR",
                "currency": "EUR",
            }

        parser = LexborHTMLParser(html_content)
        full_text = parser.text(strip=True)

        title_node = parser.css_first("h1, .detail-title, .bien-title, .title, title")
        title_text = title_node.text(strip=True) if title_node else "Enchères Domaines"
        title = clean_html_text(title_text, max_length=200)

        desc_node = parser.css_first(".description, .descriptif, #description, .content-bien, div.content")
        desc_raw = desc_node.text(strip=True) if desc_node else full_text
        description = clean_html_text(desc_raw, max_length=1500)

        valuation_amount = 0.0
        starting_bid = 0.0
        end_date: Optional[datetime] = None
        location = ""
        auction_id = cls._extract_auction_id(url, full_text, 1)

        for row in parser.css("tr, div.row, dl"):
            row_text = row.text(strip=True).lower()
            if "estimation" in row_text or "valeur" in row_text:
                val = cls.clean_french_currency(row.text(strip=True))
                if val > 0:
                    valuation_amount = val
            if "mise à prix" in row_text or "première enchère" in row_text or "prix" in row_text:
                bid = cls.clean_french_currency(row.text(strip=True))
                if bid > 0:
                    starting_bid = bid
            if "fin de" in row_text or "clôture" in row_text or "date limit" in row_text:
                dt = cls.parse_french_date(row.text(strip=True))
                if dt:
                    end_date = dt
            if "lieu" in row_text or "département" in row_text or "ville" in row_text:
                location = clean_html_text(row.text(strip=True), max_length=100)

        if valuation_amount == 0.0:
            valuation_amount = cls._extract_tagged_currency(full_text, ["estimation", "valeur estimée", "valeur"])
        if starting_bid == 0.0:
            starting_bid = cls._extract_tagged_currency(full_text, ["mise à prix", "première enchère", "offre minimale"])

        if valuation_amount == 0.0 and starting_bid > 0.0:
            valuation_amount = starting_bid
        elif starting_bid == 0.0 and valuation_amount > 0.0:
            starting_bid = valuation_amount

        if not end_date:
            end_date = cls.parse_french_date(full_text)

        return {
            "auction_id": auction_id,
            "title": title,
            "description": description,
            "starting_bid": starting_bid,
            "minimum_bid": starting_bid,
            "valuation_amount": valuation_amount,
            "end_date": end_date,
            "url": url,
            "location": location,
            "country": "FR",
            "currency": "EUR",
        }

    parse_item_detail = parse_auction_detail

    @staticmethod
    def clean_french_currency(value_str: str) -> float:
        """Converts French currency string (e.g., '1 200,00 €', '1.250,50 EUR', '500 €') to float."""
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


class ZollClient(BaseGlobalClient):
    """Scraper client for German Federal Customs Auctions (zoll-auktion.de)."""

    DEFAULT_CATEGORY_URL: str = "https://www.zoll-auktion.de/auktion/kategorie/Technik_Elektronik/1"

    def __init__(self, client: Optional[AsyncClient] = None) -> None:
        super().__init__(client=client, country_code="DE")

    @property
    def portal_id(self) -> str:
        return "zoll_de"

    @property
    def portal_name(self) -> str:
        return "Zoll Auktion (Germany)"

    async def fetch_active_auctions(
        self, category_url: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Fetches active auctions from German federal customs portal."""
        target_url = category_url or self.DEFAULT_CATEGORY_URL
        auctions: List[Dict[str, Any]] = []
        try:
            res = await self.client.get(target_url, timeout=10.0)
            if res.status_code == 200:
                auctions = ZollParser.parse_auction_list(res.text)
                logger.info(
                    f"Successfully fetched {len(auctions)} German Customs auctions ({self.portal_name})."
                )
            else:
                logger.warning(
                    f"Zoll Auktion returned status code {res.status_code} for URL {target_url}"
                )
        except Exception as e:
            logger.warning(f"Error fetching German Customs auctions: {e}")
        return auctions

    async def fetch_auction_detail(self, url: str) -> Dict[str, Any]:
        """Fetches detailed information for a specific German Customs auction item."""
        try:
            res = await self.client.get(url, timeout=10.0)
            if res.status_code == 200:
                return ZollParser.parse_auction_detail(res.text, url=url)
        except Exception as e:
            logger.warning(f"Error fetching Zoll auction detail from {url}: {e}")
        return {
            "title": "Unknown Zoll Auction",
            "valuation_amount": 0.0,
            "starting_bid": 0.0,
            "minimum_bid": 0.0,
            "end_date": None,
            "url": url,
            "auction_id": "ZOLL-0",
            "country": "DE",
            "currency": "EUR",
        }


class EncheresPubliquesClient(BaseGlobalClient):
    """Scraper client for French State & Judicial Auctions (encheres-domaines.gouv.fr)."""

    DEFAULT_CATEGORY_URL: str = "https://www.encheres-domaines.gouv.fr/hermes/biens-mobiliers"

    def __init__(self, client: Optional[AsyncClient] = None) -> None:
        super().__init__(client=client, country_code="FR")

    @property
    def portal_id(self) -> str:
        return "encheres_fr"

    @property
    def portal_name(self) -> str:
        return "Enchères Domaines (France)"

    async def fetch_active_auctions(
        self, category_url: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Fetches active auctions from French state & judicial auctions portal."""
        target_url = category_url or self.DEFAULT_CATEGORY_URL
        auctions: List[Dict[str, Any]] = []
        try:
            res = await self.client.get(target_url, timeout=10.0)
            if res.status_code == 200:
                auctions = EncheresParser.parse_auction_list(res.text)
                logger.info(
                    f"Successfully fetched {len(auctions)} French State auctions ({self.portal_name})."
                )
            else:
                logger.warning(
                    f"Enchères Domaines returned status code {res.status_code} for URL {target_url}"
                )
        except Exception as e:
            logger.warning(f"Error fetching French State auctions: {e}")
        return auctions

    async def fetch_auction_detail(self, url: str) -> Dict[str, Any]:
        """Fetches detailed information for a specific French State auction item."""
        try:
            res = await self.client.get(url, timeout=10.0)
            if res.status_code == 200:
                return EncheresParser.parse_auction_detail(res.text, url=url)
        except Exception as e:
            logger.warning(f"Error fetching French State auction detail from {url}: {e}")
        return {
            "title": "Unknown French Auction",
            "valuation_amount": 0.0,
            "starting_bid": 0.0,
            "minimum_bid": 0.0,
            "end_date": None,
            "url": url,
            "auction_id": "ENCHERES-0",
            "country": "FR",
            "currency": "EUR",
        }
