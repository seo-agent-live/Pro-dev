"""Small explicit provider registry for extensible adapter selection."""
from .base import AgentProvider, ProviderError


class ProviderRegistry:
    def __init__(self):
        self._providers: dict[str, AgentProvider] = {}

    def register(self, provider: AgentProvider) -> None:
        name = provider.name.strip().casefold()
        if not name:
            raise ProviderError("Provider name must not be empty")
        if name in self._providers:
            raise ProviderError(f"Provider is already registered: {name}")
        self._providers[name] = provider

    def get(self, name: str) -> AgentProvider:
        try:
            return self._providers[name.casefold()]
        except KeyError as exc:
            raise ProviderError(f"Provider is not registered: {name}") from exc

    def names(self) -> list[str]:
        return sorted(self._providers)
