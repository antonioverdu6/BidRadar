import pytest
from unittest.mock import MagicMock, patch
from src.utils.ollama_lifecycle import OllamaLifecycle

def test_ollama_lifecycle_is_running_true():
    mock_response = MagicMock()
    mock_response.status_code = 200
    with patch("httpx.Client.get", return_value=mock_response):
        manager = OllamaLifecycle()
        assert manager.is_running() is True

def test_ollama_lifecycle_is_running_false():
    with patch("httpx.Client.get", side_effect=Exception("Connection refused")):
        manager = OllamaLifecycle()
        assert manager.is_running() is False

def test_ollama_lifecycle_start_when_already_running():
    with patch.object(OllamaLifecycle, "is_running", return_value=True):
        manager = OllamaLifecycle()
        res = manager.start()
        assert res is True
        assert manager._was_already_running is True
        assert manager.process is None

def test_ollama_lifecycle_unload_model():
    mock_post = MagicMock()
    mock_post.status_code = 200
    with patch("httpx.Client.post", return_value=mock_post):
        manager = OllamaLifecycle(model_name="qwen2.5:7b")
        res = manager.unload_model()
        assert res is True

@pytest.mark.anyio
async def test_ollama_lifecycle_async_context():
    with patch.object(OllamaLifecycle, "is_running", return_value=True):
        with patch.object(OllamaLifecycle, "unload_model_async", return_value=True) as mock_unload:
            async with OllamaLifecycle(model_name="qwen2.5:7b") as manager:
                assert manager._was_already_running is True
            mock_unload.assert_called_once()
