# OLX via JSON API + curl_cffi — short design (approved 2026-12-16)

## Why
OLX has the most target stock (≈295 Cayenne, 132 X4, 141 Macan nationwide) but returned nothing on GitHub Actions: Akamai answers 403 "Access Denied".

## Findings
- Probe run 49849605908 (Actions): `curl_cffi` with **safari** or **firefox** impersonation → 200 for both the HTML and `/api/relevance/v4/search`; **chrome** impersonation → 403. Plain httpx from a home connection hangs.
- The API returns structured fields (year, mileage, fuel, variant, price, city).
- TeamBHP: Cloudflare challenge on Actions with every fingerprint → out of scope (home-PC runner, later).
- Spinny: working; 163 luxury cars, none diesel X3/X4/Porsche today.

## Approaches
1. **curl_cffi + OLX JSON API on Actions** (picked): no browser, structured data, zero infrastructure.
2. Local best-effort runner on the user's PC: not needed for OLX now that Actions works.
3. Residential proxy: costs money and solves a problem we don't have.

## Design
- `scrapers/olx.py`: `curl_cffi` GET `/api/relevance/v4/search` with `category=84`, `location=1000001` (India), one query per model (porsche cayenne, porsche macan, bmw x3, bmw x4), paged until there are no more results or a page cap is hit.
- Impersonation order: safari → firefox; on 403 try the next one.
- Map API params → `CarListing` (year, mileage, petrol=fuel, variant, price, city→location, state via `filters.state_for`).
- Fail loudly: zero raw items across all queries = blocked → raise (the run fails and the user gets an email). Zero *valid* after filtering is fine.
- Add `curl_cffi` to `requirements-scrape.txt`. Playwright stays (TeamBHP fallback).
- Spinny: log how many cars it scanned and how many matched.
- Docs: CLAUDE.md strategy table, CHANGELOG, TODO B5.

## Non-goals
TeamBHP, local runner, DB changes.

## Builder's calls
Page cap, page size, exact param field names (verify against a live response).
