import os
import ssl
import tempfile
import logging
from typing import Optional
import httpx
from cryptography.hazmat.primitives.serialization import pkcs12, Encoding, PrivateFormat, NoEncryption
from src.utils.http_client import get_async_client

logger = logging.getLogger(__name__)

class BoeClient:
    def __init__(self, timeout: int = 30, client: Optional[httpx.AsyncClient] = None):
        self.base_url = "https://subastas.boe.es"
        self.is_external_client = client is not None
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Referer": "https://subastas.boe.es/subastas_ava.php"
        }
        
        ssl_context: Optional[ssl.SSLContext] = None
        cert_path = os.getenv("BOE_CERT_PATH")
        cert_password = os.getenv("BOE_CERT_PASSWORD", "")
        
        if cert_path and os.path.exists(cert_path):
            try:
                ssl_context = self._create_ssl_context(cert_path, cert_password)
                logger.info("Using mTLS Client Certificate from BOE_CERT_PATH.")
            except Exception as e:
                logger.error(f"Failed to load client certificate from {cert_path}: {e}")

        cookie_str = os.getenv("BOE_SESSION_COOKIE")
        if cookie_str:
            headers["Cookie"] = cookie_str
            logger.info("Using authenticated BOE_SESSION_COOKIE from environment.")

        if client:
            self.client = client
        else:
            self.client = httpx.AsyncClient(
                base_url=self.base_url,
                timeout=timeout,
                follow_redirects=True,
                headers=headers,
                verify=ssl_context if ssl_context else True
            )

    def _create_ssl_context(self, cert_path: str, password: str) -> ssl.SSLContext:
        """Loads PKCS12 (.pfx/.p12) certificate into an SSLContext for mTLS authentication."""
        with open(cert_path, "rb") as f:
            pfx_bytes = f.read()
        
        private_key, cert, _ = pkcs12.load_key_and_certificates(
            pfx_bytes, password.encode("utf-8") if password else None
        )
        
        if not private_key or not cert:
            raise ValueError("No valid private key or certificate found in PKCS12 file.")
            
        key_pem = private_key.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption())
        cert_pem = cert.public_bytes(Encoding.PEM)
        
        kf_path: Optional[str] = None
        cf_path: Optional[str] = None
        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix=".pem") as kf, \
                  tempfile.NamedTemporaryFile(delete=False, suffix=".pem") as cf:
                kf_path = kf.name
                cf_path = cf.name

            os.chmod(kf_path, 0o600)
            os.chmod(cf_path, 0o600)

            with open(kf_path, "wb") as f_key:
                f_key.write(key_pem)
            with open(cf_path, "wb") as f_cert:
                f_cert.write(cert_pem)
            
            ctx = ssl.create_default_context()
            ctx.load_cert_chain(certfile=cf_path, keyfile=kf_path)
            return ctx
        finally:
            if kf_path and os.path.exists(kf_path):
                try:
                    with open(kf_path, "wb") as f_zero:
                        f_zero.write(b"\x00" * len(key_pem))
                except Exception:
                    pass
                try:
                    os.unlink(kf_path)
                except Exception:
                    pass
            if cf_path and os.path.exists(cf_path):
                try:
                    os.unlink(cf_path)
                except Exception:
                    pass

    async def initialize_session(self):
        """Visits the search page to establish a session and get necessary cookies."""
        url = "/subastas_ava.php" if self.client.base_url else f"{self.base_url}/subastas_ava.php"
        await self.client.get(url)

    async def post_search(self, path: str = "/subastas_ava.php", form_data: Optional[dict] = None) -> str:
        """Submits a POST search request to the BOE search form."""
        url = path if self.client.base_url else f"{self.base_url}{path}"
        try:
            response = await self.client.post(url, data=form_data)
            response.raise_for_status()
            return response.text
        except httpx.HTTPError as e:
            logger.error(f"Error executing POST search on {path}: {e}")
            raise

    async def fetch_page(self, path: str, params: Optional[dict] = None) -> str:
        """Fetches a page from the BOE portal using the existing session."""
        url = path if self.client.base_url else f"{self.base_url}{path}"
        try:
            response = await self.client.get(url, params=params)
            response.raise_for_status()
            return response.text
        except httpx.HTTPError as e:
            logger.error(f"Error fetching page {path}: {e}")
            raise

    async def fetch_bytes(self, path: str, params: Optional[dict] = None) -> bytes:
        """Fetches raw binary content (e.g. PDF attachments) from the BOE portal."""
        url = path if self.client.base_url else f"{self.base_url}{path}"
        try:
            response = await self.client.get(url, params=params)
            response.raise_for_status()
            return response.content
        except httpx.HTTPError as e:
            logger.error(f"Error fetching binary file from {path}: {e}")
            return b""

    async def close(self):
        if not self.is_external_client:
            await self.client.aclose()
