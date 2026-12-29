"""With the real river maps. The first run loads them, 0.5 GB for all nine regions: pytest -m network"""

import pytest

import riverwhy as rw
from riverwhy import places, tables

pytestmark = pytest.mark.network
pytest.importorskip("gaugelink")


@pytest.mark.parametrize("region", tables.REGIONS)
def test_the_map_still_has_the_numbers_of_the_tables(region):
    known = tables.checks().query("region == @region")
    found = places.on_rivers(known.lat.tolist(), known.lon.tolist())
    assert [(p.spot.first, p.spot.last) for p in found] == list(zip(known["first"], known["last"]))


def test_a_place_without_a_station():
    """The Swartkops in South Africa, right below the largest plant on it."""
    answer = rw.why((-33.794, 25.456), flow=0.34)
    assert answer.plants.name.tolist() == ["Kelvin Jones", "St Albans Prison"]
    assert 250_000 < answer.people < 300_000
    assert 10 < answer.share < 14 and 80 < answer.share_that_day < 95
