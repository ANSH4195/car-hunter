"""
Spinny scraper — direct REST API (no Playwright/crawl4ai needed).
API: https://api.spinny.com/v3/api/listing/v6/
- All-India: no `city` param = every Spinny city.
- Targets (BMW, Porsche) are all in car_category=luxury; model filtering happens
  in filters.is_valid. (The make=/model= params return 0 results as of 2026-12,
  so they are not used.)
Response fields: id, make, model, variant, make_year, price, mileage, fuel_type,
  transmission, color, city, permanent_url, images[0].file.absurl
"""
from __future__ import annotations
import time
import httpx
from scrapers.base import CarListing
from filters import state_for

SOURCE = "spinny"
BASE   = "https://www.spinny.com"
API    = "https://api.spinny.com/v3/api/listing/v6/"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Origin": "https://www.spinny.com",
    "Referer": "https://www.spinny.com/",
    "Accept": "application/json",
}


MAKE_NORM = {"bmw": "BMW", "porsche": "Porsche"}


def _parse_listing(item: dict) -> CarListing | None:
    try:
        make_raw = (item.get("make") or "").lower().strip()
        make     = MAKE_NORM.get(make_raw, make_raw.title())
        model    = (item.get("model") or "").strip()
        variant  = (item.get("variant") or "").strip()
        year     = int(item.get("make_year") or 0)
        price    = int(float(item.get("price") or 0))
        kms      = int(item.get("mileage") or 0)
        fuel     = (item.get("fuel_type") or "diesel").strip()
        trans    = (item.get("transmission") or "").strip().title()
        color    = (item.get("color") or "").strip().title()
        city     = (item.get("city") or "").strip()

        perm_url = item.get("permanent_url") or ""
        url = f"{BASE}{perm_url}" if perm_url.startswith("/") else perm_url

        images  = item.get("images") or []
        img_src = ""
        if images and isinstance(images[0], dict):
            file_obj = images[0].get("file") or {}
            raw = file_obj.get("absurl") or ""
            img_src = ("https:" + raw) if raw.startswith("//") else raw

        if not all([make, model, year, price]):
            return None

        return CarListing(
            make=make, model=model, variant=variant, year=year,
            kms=kms, fuel=fuel, transmission=trans, color=color,
            location=city, state=state_for(city), price=price,
            image_url=img_src, source_name=SOURCE, source_url=url,
        )
    except Exception as e:
        print(f"[spinny] parse error: {e}")
        return None


def _fetch_pages(client: httpx.Client, params: dict) -> list[CarListing]:
    results: list[CarListing] = []
    seen_urls: set[str] = set()
    for page in range(1, 11):
        try:
            resp = client.get(API, params={**params, "page": page, "page_size": 20})
            if resp.status_code != 200:
                print(f"[spinny] HTTP {resp.status_code} — {params}")
                break
            data  = resp.json()
            items = data.get("results") or []
            if not items:
                break
            new_this_page = 0
            for item in items:
                listing = _parse_listing(item)
                if listing and listing.source_url not in seen_urls:
                    seen_urls.add(listing.source_url)
                    results.append(listing)
                    new_this_page += 1
            if new_this_page == 0 or not data.get("next"):
                break
            time.sleep(0.5)
        except Exception as e:
            print(f"[spinny] error (page {page}, {params}): {e}")
            break
    return results


def scrape() -> list[CarListing]:
    results: list[CarListing] = []
    seen_urls: set[str] = set()

    with httpx.Client(headers=HEADERS, timeout=20, follow_redirects=True) as client:
        for listing in _fetch_pages(client, {"car_category": "luxury", "fuel_type": "diesel"}):
            if listing.source_url not in seen_urls:
                seen_urls.add(listing.source_url)
                results.append(listing)

    return results
