from app.providers.base import BaseProvider, ProviderMetadata
from app.providers.gemini_adapter import GeminiAdapter
from app.providers.openai_adapter import OpenAIAdapter


class ProviderRegistry:
    def __init__(self) -> None:
        self._providers: dict[str, BaseProvider] = {}
        self.register(GeminiAdapter())
        self.register(OpenAIAdapter())

    def register(self, provider: BaseProvider) -> None:
        self._providers[provider.provider_name] = provider

    def get(self, provider_name: str) -> BaseProvider:
        key = provider_name.lower().strip()
        if key not in self._providers:
            raise KeyError(f"Unsupported provider: {provider_name}")
        return self._providers[key]

    def list_providers(self) -> list[ProviderMetadata]:
        return [provider.metadata() for provider in self._providers.values()]


registry = ProviderRegistry()
