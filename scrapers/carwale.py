"""
CarWale scraper — all-India target model pages.
URL: /used/{make}-{model}/  (no city segment = nationwide; server-side model filter).
Page 1 data lives in Next.js Flight chunks (`self.__next_f.push`) under the
`usedSearch` key (the old `window.__INITIAL_STATE__` blob is gone, 2026-12).
Further pages: `usedSearch.nextPageUrl` points at `/api/stocks/?pn=N...`, which
returns JSON with the same `stocks` / `nextPageUrl` shape.
Diesel filter applied in code (no server-side fuel param exists).
"""
from __future__ import annotations
import httpx
from scrapers.base import CarListing
from scrapers.nextflight import flight_text, decode_after
from filters import state_for

SOURCE = "carwale"
BASE   = "https://www.carwale.com"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept-Language": "en-IN,en;q=0.9",
    "Referer": "https://www.google.com/",
}

# Carwale URL slugs: {make}-{model}
MODEL_SLUGS = ["bmw-x3", "bmw-x4", "porsche-macan", "porsche-cayenne"]

MAX_PAGES = 15   # ~24 stocks/page; BMW X3 has ~215 nationwide (mostly 20d)


def _model_url(slug: str) -> str:
    return f"{BASE}/used/{slug}/"


def _first_page(html: str) -> tuple[list[dict], str]:
    used, _ = decode_after(flight_text(html), "usedSearch")
    if not isinstance(used, dict):
        return [], ""
    return used.get("stocks") or [], used.get("nextPageUrl") or ""


def _to_listing(stock: dict) -> CarListing | None:
    try:
        if stock.get("isSimilarStockListing"):
            return None
        fuel = stock.get("fuel", "")
        if fuel.lower() != "diesel":
            return None

        make    = stock.get("makeName", "") or (stock.get("makeMaskingName") or "").title()
        model   = stock.get("rootName", "") or stock.get("modelName", "")
        variant = stock.get("versionName", "") or stock.get("trimName", "")
        if not make:
            # carName is "BMW X3 xDrive30d ..." — first token is the make
            make = (stock.get("carName") or "").split(" ")[0]
        year    = int(stock.get("makeYear") or 0)
        kms     = int(stock.get("kmNumeric") or 0)
        price   = int(stock.get("priceNumeric") or 0)
        trans   = stock.get("transmission", "")
        city    = stock.get("cityName", "") or stock.get("areaName", "")
        state   = state_for(city)

        image_url = stock.get("imageUrl", "")
        if not image_url and stock.get("stockImages"):
            imgs = stock["stockImages"]
            if isinstance(imgs, list) and imgs:
                image_url = imgs[0].get("url", "")

        rel_url = stock.get("url", "")
        url = rel_url if rel_url.startswith("http") else f"{BASE}{rel_url}"

        if not all([make, model, year, price]):
            return None

        return CarListing(
            make=make, model=model, variant=variant, year=year,
            kms=kms, fuel=fuel, transmission=trans, color="",
            location=city, state=state, price=price, image_url=image_url,
            source_name=SOURCE, source_url=url,
        )
    except Exception as e:
        print(f"[carwale] stock parse error: {e}")
        return None


def _fetch_model(client: httpx.Client, slug: str) -> list[dict]:
    url = _model_url(slug)
    resp = client.get(url)
    if resp.status_code != 200:
        print(f"[carwale] {url} → {resp.status_code}")
        return []
    stocks, next_url = _first_page(resp.text)
    all_stocks = list(stocks)

    for _ in range(MAX_PAGES - 1):
        if not next_url or not stocks:
            break
        api_url = next_url if next_url.startswith("http") else f"{BASE}{next_url}"
        resp = client.get(api_url, headers={"Accept": "application/json"})
        if resp.status_code != 200:
            print(f"[carwale] {api_url} → {resp.status_code}")
            break
        data     = resp.json()
        stocks   = data.get("stocks") or []
        next_url = data.get("nextPageUrl") or ""
        all_stocks.extend(stocks)
    return all_stocks


def scrape() -> list[CarListing]:
    results: list[CarListing] = []
    seen_urls: set[str] = set()
    with httpx.Client(headers=HEADERS, timeout=30, follow_redirects=True) as client:
        for slug in MODEL_SLUGS:
            try:
                stocks = _fetch_model(client, slug)
            except Exception as e:
                print(f"[carwale] error {slug}: {e}")
                continue
            for stock in stocks:
                listing = _to_listing(stock)
                if listing and listing.source_url not in seen_urls:
                    seen_urls.add(listing.source_url)
                    results.append(listing)
    return results
