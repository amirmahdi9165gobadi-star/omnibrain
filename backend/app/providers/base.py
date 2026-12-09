from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import AsyncIterator


@dataclass
class ProviderMetadata:
    name: str
    display_name: str
    models: list[str]


class BaseProvider(ABC):
    provider_name: str
    display_name: str

    @abstractmethod
    def list_models(self) -> list[str]:
        """Return supported model identifiers for this provider."""
        raise NotImplementedError

    @abstractmethod
    async def stream_generate(
        self,
        prompt: str,
        model: str,
        api_key: str,
        temperature: float = 0.7,
    ) -> AsyncIterator[str]:
        """Yield text chunks asynchronously from the provider API."""
        raise NotImplementedError
        if False:
            yield ""

    def metadata(self) -> ProviderMetadata:
        return ProviderMetadata(
            name=self.provider_name,
            display_name=self.display_name,
            models=self.list_models(),
        )
