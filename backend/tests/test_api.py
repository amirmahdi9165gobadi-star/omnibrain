import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.orchestrator import MultiProviderOrchestrator, ProviderTarget
from app.providers.base import BaseProvider
from app.providers.registry import registry
from app.security import decrypt_api_key, encrypt_api_key, mask_api_key


def test_api_key_encryption_roundtrip():
    secret = "sk-test-1234567890abcdef"
    encrypted = encrypt_api_key(secret)
    assert encrypted != secret
    assert decrypt_api_key(encrypted) == secret
    assert mask_api_key(secret) == "sk-t...cdef"


def test_registry_contains_default_providers():
    providers = {p.name for p in registry.list_providers()}
    assert "gemini" in providers
    assert "openai" in providers
    with pytest.raises(KeyError):
        registry.get("unknown-provider")


@pytest.mark.asyncio
async def test_health_and_providers_endpoints():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        health_res = await client.get("/health")
        assert health_res.status_code == 200
        assert health_res.json()["status"] == "ok"

        providers_res = await client.get("/api/providers")
        assert providers_res.status_code == 200
        names = [item["name"] for item in providers_res.json()]
        assert "gemini" in names
        assert "openai" in names


class _MockProvider(BaseProvider):
    provider_name = "mock"
    display_name = "Mock"

    def list_models(self) -> list[str]:
        return ["mock-1"]

    async def stream_generate(self, prompt: str, model: str, api_key: str, temperature: float = 0.7):
        for word in ["Hello", " ", "OmniBrain"]:
            yield word


@pytest.mark.asyncio
async def test_orchestrator_streams_events():
    registry.register(_MockProvider())
    orch = MultiProviderOrchestrator()
    events = []
    async for evt in orch.stream_comparison(
        prompt="Hi",
        targets=[ProviderTarget(provider="mock", model="mock-1", api_key="test")],
    ):
        events.append(evt)

    chunk_text = "".join(e["delta"] for e in events if e["event"] == "chunk")
    done_events = [e for e in events if e["event"] == "done"]
    assert chunk_text == "Hello OmniBrain"
    assert len(done_events) == 1
    assert done_events[0]["content"] == "Hello OmniBrain"
