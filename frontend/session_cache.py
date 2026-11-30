"""Cache analytique borné, propre à une session et à une URL d'API."""
from datetime import datetime
from time import monotonic
from typing import Callable, MutableMapping


class AnalyticsSessionCache:
    """Réutilise brièvement les succès ; ne mémorise ni erreurs ni vues dégradées."""

    def __init__(self, state: MutableMapping, ttl: float = 60.0):
        self.state = state
        self.ttl = ttl

    def clear(self) -> None:
        self.state.pop("analytics_http_cache", None)
        self.state.pop("analytics_fetched_at", None)
        self.state.pop("analytics_index_stats", None)

    def get(self, key: tuple, fetch: Callable[[], dict]) -> dict:
        cache = self.state.setdefault("analytics_http_cache", {})
        entry = cache.get(key)
        now = monotonic()
        if entry and now - entry[0] < self.ttl:
            self.state["analytics_fetched_at"] = entry[2]
            return entry[1]
        # Supprime une entrée expirée avant la requête : pas de repli silencieux.
        cache.pop(key, None)
        payload = fetch()
        stamp = datetime.now().strftime("%H:%M:%S")
        self.state["analytics_fetched_at"] = stamp
        if not payload.get("warnings"):
            if len(cache) >= 4:
                cache.pop(next(iter(cache)))
            cache[key] = (monotonic(), payload, stamp)
        return payload
