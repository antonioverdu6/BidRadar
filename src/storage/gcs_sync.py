import os
import sqlite3
import logging
from pathlib import Path
from typing import Optional

from src.core.config import config
from src.storage.database import DatabaseStorage

logger = logging.getLogger(__name__)

class GcsSyncManager:
    """Manages downloading and uploading the SQLite auction database to/from Google Cloud Storage (GCS)."""

    def __init__(
        self,
        bucket_name: Optional[str] = None,
        blob_name: Optional[str] = None,
        db_path: Optional[Path] = None
    ):
        self.bucket_name = (
            bucket_name
            or getattr(config, "GCS_BUCKET_NAME", None)
            or os.getenv("GCS_BUCKET_NAME")
        )
        self.blob_name = (
            blob_name
            or getattr(config, "GCS_DB_BLOB_NAME", None)
            or os.getenv("GCS_DB_BLOB_NAME")
            or "auctions_tracker.db"
        )
        self.db_path = db_path or DatabaseStorage.DB_PATH

    @property
    def is_enabled(self) -> bool:
        """Returns True if a GCS bucket is configured."""
        return bool(self.bucket_name and self.bucket_name.strip())

    def download_db(self) -> bool:
        """Downloads the SQLite database from GCS prior to pipeline execution.
        
        Returns:
            bool: True if downloaded or no-op; False if download error occurred.
        """
        if not self.is_enabled:
            logger.debug("GcsSyncManager: GCS_BUCKET_NAME not set. Using local database storage.")
            return True

        try:
            from google.cloud import storage
        except ImportError:
            logger.warning("GcsSyncManager: google-cloud-storage not installed. Cannot sync from GCS.")
            return False

        try:
            logger.info(f"GcsSyncManager: Checking GCS bucket '{self.bucket_name}' for '{self.blob_name}'...")
            client = storage.Client()
            bucket = client.bucket(self.bucket_name)
            blob = bucket.blob(self.blob_name)

            if not blob.exists():
                logger.info(f"GcsSyncManager: Blob '{self.blob_name}' does not exist yet in bucket '{self.bucket_name}'. Starting fresh.")
                return True

            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            blob.download_to_filename(str(self.db_path))
            size_mb = self.db_path.stat().st_size / (1024 * 1024)
            logger.info(f"GcsSyncManager: Successfully downloaded '{self.blob_name}' ({size_mb:.2f} MB) to '{self.db_path}'.")
            return True

        except Exception as e:
            logger.error(f"GcsSyncManager: Failed to download database from GCS: {e}", exc_info=True)
            return False

    def upload_db(self) -> bool:
        """Flushes SQLite WAL journals and uploads the consolidated database to GCS.
        
        Returns:
            bool: True if uploaded or no-op; False if error occurred.
        """
        if not self.is_enabled:
            logger.debug("GcsSyncManager: GCS_BUCKET_NAME not set. Skipping GCS upload.")
            return True

        if not self.db_path.exists():
            logger.warning(f"GcsSyncManager: Local database file '{self.db_path}' not found. Skipping upload.")
            return False

        try:
            from google.cloud import storage
        except ImportError:
            logger.warning("GcsSyncManager: google-cloud-storage not installed. Cannot upload to GCS.")
            return False

        # 1. Truncate SQLite WAL journal to ensure all writes are in the primary .db file
        try:
            with sqlite3.connect(self.db_path, timeout=15) as conn:
                conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
            logger.debug("GcsSyncManager: Successfully executed PRAGMA wal_checkpoint(TRUNCATE).")
        except Exception as e:
            logger.warning(f"GcsSyncManager: SQLite WAL checkpoint warning: {e}")

        # 2. Upload to GCS
        try:
            logger.info(f"GcsSyncManager: Uploading '{self.db_path}' to gs://{self.bucket_name}/{self.blob_name}...")
            client = storage.Client()
            bucket = client.bucket(self.bucket_name)
            blob = bucket.blob(self.blob_name)

            blob.upload_from_filename(str(self.db_path))
            size_mb = self.db_path.stat().st_size / (1024 * 1024)
            logger.info(f"GcsSyncManager: Successfully uploaded '{self.blob_name}' ({size_mb:.2f} MB) to GCS bucket '{self.bucket_name}'.")
            return True

        except Exception as e:
            logger.error(f"GcsSyncManager: Failed to upload database to GCS: {e}", exc_info=True)
            return False
