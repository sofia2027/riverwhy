import pytest
import toy

from riverwhy import finding, tables


@pytest.fixture
def river(monkeypatch):
    """The made-up river instead of the real tables."""
    for name in ("plants", "splits", "stations", "values", "pairs"):
        monkeypatch.setattr(tables, name, getattr(toy, name))
    monkeypatch.setattr(tables, "people", lambda block: toy.people())
    finding._keys.cache_clear()
    yield
    finding._keys.cache_clear()
