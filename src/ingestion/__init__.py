from src.ingestion.base_client import BaseAuctionClient
from src.ingestion.client import BoeClient
from src.ingestion.escrapalia_client import EscrapaliaClient
from src.ingestion.eactivos_client import EActivosClient
from src.ingestion.gobid_client import GobidClient

__all__ = [
    "BaseAuctionClient",
    "BoeClient",
    "EscrapaliaClient",
    "EActivosClient",
    "GobidClient"
]
