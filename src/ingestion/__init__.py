from src.ingestion.base_client import BaseAuctionClient
from src.ingestion.boe_client import BoeClient
from src.ingestion.connectors.escrapalia_client import EscrapaliaClient
from src.ingestion.connectors.eactivos import EActivosClient
from src.ingestion.connectors.gobid import GobidClient
from src.ingestion.connectors.tgss import TgssClient
from src.ingestion.connectors.troostwijk import TroostwijkClient
from src.ingestion.connectors.activos_concursales import ActivosConcursalesClient
from src.ingestion.connectors.aeat import AeatClient
from src.ingestion.connectors.pnsd import PnsdClient

__all__ = [
    "BaseAuctionClient",
    "BoeClient",
    "EscrapaliaClient",
    "EActivosClient",
    "GobidClient",
    "TgssClient",
    "TroostwijkClient",
    "ActivosConcursalesClient",
    "AeatClient",
    "PnsdClient"
]
