"""
Main entry point — runs all scrapers, filters results, upserts to Supabase.
Run locally: python scrape.py
Run via GitHub Actions: triggered by cron at 04:30 UTC (10:00 AM IST)
"""
import os
import sys
from dotenv import load_dotenv

load_dotenv()

from filters import is_valid
import db
from scrapers import cars24, spinny, olx, teambhp, nthgear, carwale

SCRAPERS = [
    ("cars24",    cars24.scrape),
    ("spinny",    spinny.scrape),
    ("olx",       olx.scrape),
    ("teambhp",   teambhp.scrape),
    ("9thgear",   nthgear.scrape),
    ("carwale",   carwale.scrape),
]

# Sources that can legitimately return nothing:
#   cars24  — server-side filter is exact, so 0 matches is normal; the scraper
#             raises instead if the page structure itself is missing
#   olx     — already-seen ads are skipped, so empty is normal; the scraper
#             raises instead when the API returns no ads at all (blocked)
#   teambhp — IP-blocked on GitHub Actions (TODO B3b)
# Every other source returns *something* each run (Carwale includes nearby-city
# stock, Spinny/9thgear list whole luxury feeds), so an empty result there
# means the site changed and the scraper broke.
ALLOW_EMPTY = {"cars24", "olx", "teambhp"}


def main() -> None:
    total_found = 0
    total_new   = 0
    broken: list[str] = []

    existing_ids = db.fetch_all_ids()
    print(f"Loaded {len(existing_ids)} existing listing IDs")

    for name, scrape_fn in SCRAPERS:
        print(f"\n── {name} ──")
        try:
            listings = scrape_fn()
            print(f"  fetched: {len(listings)}")
            if not listings and name not in ALLOW_EMPTY:
                broken.append(name)
            valid = [c for c in listings if is_valid(c)]
            print(f"  valid:   {len(valid)}")
            new = [l for l in valid if l.listing_id() not in existing_ids]
            print(f"  new:     {len(new)}")
            for car in new:
                db.upsert(car)
                existing_ids.add(car.listing_id())
                total_new += 1
            total_found += len(valid)
        except Exception as e:
            print(f"  ERROR: {e}")
            broken.append(name)

    print(f"\n✓ Done — {total_found} valid listings, {total_new} new upserted to Supabase")

    if broken:
        # Non-zero exit fails the GitHub Actions run, which emails the repo owner.
        print(f"\n✗ Scrapers returned nothing or crashed: {', '.join(broken)} — site may have changed")
        sys.exit(1)


if __name__ == "__main__":
    main()
