"""Non-régressions du cache de présentation ; aucune lecture de corpus."""
from unittest.mock import Mock
import pytest
from frontend.session_cache import AnalyticsSessionCache


def test_cache_is_session_scoped_and_keyed_by_api_and_filters():
    fetch = Mock(return_value={"warnings": [], "value": 1})
    first = AnalyticsSessionCache({})
    first.get(("8000", "PDF"), fetch)
    first.get(("8000", "PDF"), fetch)
    assert fetch.call_count == 1
    first.get(("8001", "PDF"), fetch)
    first.get(("8000", "TXT"), fetch)
    AnalyticsSessionCache({}).get(("8000", "PDF"), fetch)
    assert fetch.call_count == 4


def test_expiry_and_explicit_refresh_obtain_new_values(monkeypatch):
    clock = [10.0]
    monkeypatch.setattr("frontend.session_cache.monotonic", lambda: clock[0])
    cache = AnalyticsSessionCache({})
    fetch = Mock(side_effect=[{"value": 1}, {"value": 2}, {"value": 3}])
    assert cache.get(("api",), fetch)["value"] == 1
    clock[0] = 69
    assert cache.get(("api",), fetch)["value"] == 1
    clock[0] = 70
    assert cache.get(("api",), fetch)["value"] == 2
    cache.clear()
    assert cache.get(("api",), fetch)["value"] == 3


def test_degraded_and_failed_responses_are_not_reused():
    cache = AnalyticsSessionCache({})
    fetch = Mock(side_effect=[{"warnings": ["Accès refusé"]}, RuntimeError("offline"), {"warnings": []}])
    assert cache.get(("api",), fetch)["warnings"]
    with pytest.raises(RuntimeError):
        cache.get(("api",), fetch)
    assert cache.get(("api",), fetch)["warnings"] == []
    assert fetch.call_count == 3


def test_cache_memory_is_bounded():
    state = {}
    cache = AnalyticsSessionCache(state)
    for i in range(20):
        cache.get((i,), lambda: {"warnings": []})
    assert len(state["analytics_http_cache"]) == 4
