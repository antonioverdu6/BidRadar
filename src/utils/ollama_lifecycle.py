import os
import time
import shutil
import logging
import asyncio
import subprocess
import httpx
from typing import Optional
from src.core.config import config

logger = logging.getLogger(__name__)

class OllamaLifecycle:
    """Manages the local Ollama process and GPU/RAM memory lifecycle.
    
    1. Ensures the Ollama HTTP server is running (spawns 'ollama serve' if offline).
    2. Allows offline batch extraction & appraisal to execute at full speed.
    3. Explicitly unloads model weights from VRAM/RAM ('keep_alive': 0) upon completion.
    4. Terminates the spawned Ollama background process if it was launched by this manager.
    """

    def __init__(
        self,
        host: Optional[str] = None,
        model_name: Optional[str] = None,
        startup_timeout_sec: float = 12.0
    ):
        raw_host = host or getattr(config, "OLLAMA_HOST", None) or os.getenv("OLLAMA_HOST") or "http://localhost:11434"
        self.host = raw_host.rstrip("/").rstrip("/v1")
        self.model_name = model_name or getattr(config, "OLLAMA_MODEL", None) or os.getenv("OLLAMA_MODEL") or "qwen2.5:7b"
        self.startup_timeout_sec = startup_timeout_sec
        self.process: Optional[subprocess.Popen] = None
        self._was_already_running = False

    def is_running(self) -> bool:
        """Verifies if the Ollama HTTP server is responsive."""
        try:
            with httpx.Client(timeout=1.0) as client:
                r = client.get(f"{self.host}/api/tags")
                return r.status_code == 200
        except Exception:
            return False

    async def is_running_async(self) -> bool:
        """Asynchronous verification of Ollama HTTP server."""
        try:
            async with httpx.AsyncClient(timeout=1.0) as client:
                r = await client.get(f"{self.host}/api/tags")
                return r.status_code == 200
        except Exception:
            return False

    def start(self) -> bool:
        """Starts the Ollama server process if not already running."""
        if self.is_running():
            self._was_already_running = True
            logger.info("Local Ollama server is already running.")
            return True

        ollama_bin = shutil.which("ollama")
        if not ollama_bin:
            local_appdata = os.getenv("LOCALAPPDATA", "")
            win_path = os.path.join(local_appdata, "Programs", "Ollama", "ollama.exe")
            if os.path.exists(win_path):
                ollama_bin = win_path

        if not ollama_bin:
            logger.warning("Ollama executable not found in PATH or standard locations. Skipping process start.")
            return False

        logger.info(f"Spawning local Ollama daemon via '{ollama_bin} serve'...")
        try:
            creationflags = 0
            if os.name == "nt":
                creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)

            self.process = subprocess.Popen(
                [ollama_bin, "serve"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=creationflags
            )
        except Exception as e:
            logger.error(f"Failed to spawn Ollama daemon: {e}")
            return False

        start_time = time.time()
        while time.time() - start_time < self.startup_timeout_sec:
            if self.is_running():
                logger.info(f"Local Ollama server successfully started and healthy in {time.time() - start_time:.2f}s.")
                return True
            time.sleep(0.5)

        logger.warning(f"Ollama daemon started but failed health check within {self.startup_timeout_sec}s.")
        return False

    def unload_model(self) -> bool:
        """Explicitly unloads the model from VRAM/RAM by sending keep_alive: 0."""
        try:
            url = f"{self.host}/api/generate"
            payload = {"model": self.model_name, "keep_alive": 0}
            with httpx.Client(timeout=5.0) as client:
                r = client.post(url, json=payload)
                if r.status_code == 200:
                    logger.info(f"Model '{self.model_name}' successfully evicted from VRAM/RAM (keep_alive: 0).")
                    return True
        except Exception as e:
            logger.debug(f"Ollama model unload request skipped/failed: {e}")
        return False

    async def unload_model_async(self) -> bool:
        """Asynchronously unloads the model from VRAM/RAM."""
        try:
            url = f"{self.host}/api/generate"
            payload = {"model": self.model_name, "keep_alive": 0}
            async with httpx.AsyncClient(timeout=5.0) as client:
                r = await client.post(url, json=payload)
                if r.status_code == 200:
                    logger.info(f"Model '{self.model_name}' successfully evicted from VRAM/RAM (keep_alive: 0).")
                    return True
        except Exception as e:
            logger.debug(f"Ollama model unload request skipped/failed: {e}")
        return False

    def stop(self) -> None:
        """Unloads model from VRAM and shuts down spawned Ollama daemon if applicable."""
        self.unload_model()

        if self.process and not self._was_already_running:
            logger.info("Stopping spawned local Ollama daemon...")
            try:
                self.process.terminate()
                try:
                    self.process.wait(timeout=3.0)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait(timeout=1.0)
                logger.info("Spawned local Ollama daemon terminated cleanly.")
            except Exception as e:
                logger.warning(f"Error terminating Ollama process: {e}")
            finally:
                self.process = None

    async def __aenter__(self):
        self.start()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.unload_model_async()
        if self.process and not self._was_already_running:
            logger.info("Stopping spawned local Ollama daemon...")
            try:
                self.process.terminate()
                try:
                    await asyncio.to_thread(self.process.wait, 3.0)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    await asyncio.to_thread(self.process.wait, 1.0)
                logger.info("Spawned local Ollama daemon terminated cleanly.")
            except Exception as e:
                logger.warning(f"Error terminating Ollama process: {e}")
            finally:
                self.process = None

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.stop()
