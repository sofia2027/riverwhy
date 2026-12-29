import pytest
import toy

from riverwhy import tables


@pytest.fixture
def river(monkeypatch):
    """The made-up river instead of the real tables."""
    monkeypatch.setattr(tables, "plants", toy.plants)
    monkeypatch.setattr(tables, "splits", toy.splits)
    monkeypatch.setattr(tables, "people", lambda block: toy.people())
