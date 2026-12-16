"""
OLX scraper — all-India, via OLX's JSON search API (the one its web app uses).

Akamai blocks Chrome's TLS fingerprint from datacenter IPs (GitHub Actions gets
403 "Access Denied"), but curl_cffi impersonating Safari or Firefox gets 200.
One paged query per target model with petrol=diesel; the API returns exactly
those cars, with year/mileage/fuel/variant as structured parameters.
"""
from __future__ import annotations
from typing import Callable

from scrapers.base import CarListing
from filters import state_for
import db

SOURCE = "olx"
API = "https://www.olx.in/api/relevance/v4/search"
MODELS = ["porsche-cayenne", "porsche-macan", "bmw-x3", "bmw-x4"]
IMPERSONATE = ["safari", "firefox"]   # "chrome" is 403 on GitHub Actions
PAGE_SIZE = 40
MAX_PAGES = 30                        # bmw-x3 diesel ≈ 11 pages (Dec 2026)

Fetch = Callable[[dict], "dict | None"]


def _item_url(item_id: str) -> str:
    return f"https://www.olx.in/en-in/item/iid-{item_id}"


def parse_item(item: dict) -> CarListing | None:
    try:
        p = {x.get("key"): (x.get("value_name") or "").strip() for x in item.get("parameters", [])}
        if not (p.get("make") and p.get("year", "").isdigit()):
            return None
        loc = item.get("locations_resolved") or {}
        city = loc.get("ADMIN_LEVEL_3_name", "")
        images = item.get("images") or []
        title = (item.get("title") or "").strip()
        return CarListing(
            make=p["make"], model=p.get("model", ""),
            # Variant is often blank; the seller's title is then the only place
            # "30d" / "Diesel" shows up, so it stands in for the filter.
            variant=p.get("variant") or title,
            year=int(p["year"]),
            kms=int(p["mileage"]) if p.get("mileage", "").isdigit() else 0,
            fuel=p.get("petrol") or "Diesel",
            transmission=p.get("transmission", ""),
            color="", location=city,
            state=loc.get("ADMIN_LEVEL_1_name") or state_for(city),
            price=int(item["price"]["value"]["raw"]),
            image_url=images[0].get("url", "") if images else "",
            source_name=SOURCE, source_url=_item_url(item["id"]),
        )
    except Exception as e:
        print(f"[olx] item {item.get('id')} parse error: {e}")
        return None


def _make_fetch() -> Fetch:
    from curl_cffi import requests as cr
    order = list(IMPERSONATE)

    def fetch(params: dict) -> dict | None:
        while order:
            r = cr.get(API, params=params, impersonate=order[0], timeout=30)
            if r.status_code == 403:
                print(f"[olx] 403 with {order[0]} impersonation, trying next")
                order.pop(0)   # stick with whatever works for the rest of the run
                continue
            r.raise_for_status()
            return r.json()
        return None

    return fetch


def scrape(fetch: Fetch | None = None) -> list[CarListing]:
    fetch = fetch or _make_fetch()
    seen_urls = db.fetch_source_urls(SOURCE)
    results: list[CarListing] = []
    raw_total = 0

    for model in MODELS:
        for page in range(MAX_PAGES):
            data = fetch({
                "category": "84", "location": "1000001", "platform": "web-desktop",
                "size": str(PAGE_SIZE), "page": str(page),
                "model": model, "petrol": "diesel",
            })
            items = (data or {}).get("data") or []
            if not items:
                break
            raw_total += len(items)
            for item in items:
                if _item_url(item.get("id", "")) in seen_urls:
                    continue
                car = parse_item(item)
                if car:
                    results.append(car)
        print(f"[olx] {model}: running total {raw_total} ads")

    if raw_total == 0:
        # Hundreds of diesel ads exist for these models; zero means blocked or the API changed.
        raise RuntimeError("OLX API returned no ads for any model — blocked or API changed")
    return results
