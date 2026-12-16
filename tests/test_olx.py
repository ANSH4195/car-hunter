import json
import pathlib
import sys
import types

import pytest

# olx imports db (Supabase) at module level; stub it so tests run without keys.
_db = types.ModuleType("db")
_db.fetch_source_urls = lambda source: set()
sys.modules.setdefault("db", _db)

from scrapers import olx  # noqa: E402
from filters import is_valid  # noqa: E402

FIXTURE = json.loads((pathlib.Path(__file__).parent / "fixtures" / "olx_search.json").read_text())
X4_20D, X4_30D, CAYENNE = FIXTURE["data"]


def test_parse_item_maps_fields():
    car = olx.parse_item(X4_30D)
    assert (car.make, car.model, car.year) == ("BMW", "X4", 2019)
    assert car.variant == "3.0 xDrive 30d M Sport X"
    assert car.kms == 37000
    assert car.fuel == "Diesel"
    assert car.transmission == "Automatic"
    assert car.price == 3499000
    assert (car.location, car.state) == ("Thane", "Maharashtra")
    assert car.image_url == "https://apollo.olx.in:443/v1/files/fizwhmxodupk2-IN/image"
    assert car.source_url == "https://www.olx.in/en-in/item/iid-1858323292"
    assert is_valid(car)


def test_20d_is_rejected_by_filter():
    assert not is_valid(olx.parse_item(X4_20D))


def test_blank_variant_uses_title():
    car = olx.parse_item(CAYENNE)
    assert car.variant == "Porsche Cayenne, 2014, Diesel"


def test_missing_optional_fields_do_not_crash():
    item = {**X4_30D, "locations_resolved": {}, "images": [],
            "parameters": [p for p in X4_30D["parameters"] if p["key"] != "mileage"]}
    car = olx.parse_item(item)
    assert car.kms == 0 and car.location == "" and car.image_url == ""


def test_scrape_raises_when_all_queries_empty():
    with pytest.raises(RuntimeError):
        olx.scrape(fetch=lambda params: None)


def test_scrape_pages_until_empty_and_skips_seen(monkeypatch):
    calls = []

    def fetch(params):
        calls.append((params["model"], params["page"]))
        if params["model"] == "bmw-x4" and params["page"] == "0":
            return {"data": [X4_20D, X4_30D]}
        if params["model"] == "bmw-x4" and params["page"] == "1":
            return {"data": [CAYENNE]}
        return {"data": []}

    monkeypatch.setattr(olx.db, "fetch_source_urls",
                        lambda s: {"https://www.olx.in/en-in/item/iid-1863742696"})
    cars = olx.scrape(fetch=fetch)
    assert [c.source_url.rsplit("-", 1)[1] for c in cars] == ["1858323292", "1862715396"]
    assert ("bmw-x4", "2") in calls  # kept paging until an empty page
