# Car Hunter — Claude Context

Personal used car alert system, searching all of India. Scrapes 6 Indian used car marketplaces every 2 days for specific diesel vehicles, deduplicates listings, and stores them in Supabase.

## What it does
- Scrapes Cars24, Spinny, OLX, Carwale, TeamBHP, 9thgear every 2 days via GitHub Actions (10 AM IST)
- Targets: 6-cylinder diesels plus the Cayenne V8 TDI — BMW X3/X4 xDrive30d, Porsche Macan S Diesel, Porsche Cayenne Diesel (3.0 V6) and S Diesel (4.2 V8) — 2015+, <110k km, ≤₹50L, all India
- Deduplicates via SHA256 hash of make+model+variant+year+color+transmission+kms_bucket(±5k)
- Stores in Supabase (Postgres) with soft-delete support

## Stack
- Python 3.11, httpx, BeautifulSoup, crawl4ai + Playwright (JS-heavy sites), Google Gemini API (AI parsing), Supabase

## Key Files
| File | Role |
|------|------|
| `scrape.py` | Orchestrator — runs all scrapers, filters, upserts to DB |
| `db.py` | Supabase ops — upsert, soft_delete, fetch_active |
| `filters.py` | Validation — TARGETS (make, model, variant check), MIN_YEAR=2015, MAX_KMS=110000, MAX_PRICE=50L, FUEL=diesel |
| `normalizer.py` | Regex helpers for price/kms |
| `scrapers/nextflight.py` | Decodes Next.js App Router Flight chunks (`self.__next_f.push`) — used by Cars24 + Carwale |
| `schema.sql` | DB schema — single `listings` table |
| `scrapers/base.py` | `CarListing` dataclass + `listing_id()` dedup hash |
| `scrapers/*.py` | 6 scrapers (cars24, spinny, olx, teambhp, nthgear, carwale) |
| `.github/workflows/scrape.yml` | Cron `30 4 */2 * *` UTC = 10 AM IST, every 2 days |

## Scraping Strategies
| Site | Method |
|------|--------|
| Cars24 | httpx all-India `/buy-used-diesel-cars/?f=…` → Flight chunks → `content` array (the `RSC: 1` header now returns 400) |
| Carwale | httpx all-India `/used/{make}-{model}/` → Flight chunks → `usedSearch`; pages 2+ via `nextPageUrl` JSON API |
| Spinny | REST API, `car_category=luxury` feed, no `city` param = all cities (make/model params return 0). Works, but currently no target cars in stock — `valid: 0` is expected |
| 9thgear | httpx + BeautifulSoup, Bangalore-only dealer (`page=` param is ignored — always the same 25 cards) |
| OLX | `curl_cffi` (Safari impersonation, Firefox fallback — Chrome fingerprint is 403'd on Actions) → JSON API `/api/relevance/v4/search?model=<slug>&petrol=diesel`, one paged query per model; variant field, title as fallback |
| TeamBHP | httpx with spoofed headers; crawl4ai fallback on 403. Blocked by IP on Actions (Azure), so it contributes nothing there — runs locally only |

`scrape.py` exits non-zero (failing the Action → email) when a source that always returns data comes back empty, or a scraper raises. See `ALLOW_EMPTY`.

## Env Vars Required
- `SUPABASE_URL` — Supabase project URL
- `SUPABASE_KEY` — Supabase anon key
- `GEMINI_API_KEY` — Google AI Studio key (free tier)

## Run Locally
```bash
pip install -r requirements-scrape.txt
playwright install chromium
cp .env.example .env  # fill in keys
python scrape.py       # run scraper
pytest tests           # unit tests (OLX parser, filters)
```

## Changelog
Maintain `CHANGELOG.md` in the repo root. Format: `## YYYY-MM-DD` header, bullet points. Only log significant changes (new features, bug fixes with user impact, schema changes) — not minor refactors or dependency bumps.

## Target Criteria (filters.py)
- 6-cylinder diesels, plus the Cayenne S Diesel V8:
  - BMW X3, X4 — variant must contain `30d` (xDrive30d); 20d is a 4-cylinder. Unknown variant → rejected
  - Porsche Macan — diesel = S Diesel (3.0 V6)
  - Porsche Cayenne — Diesel / Platinum Edition Diesel (3.0 V6); `S Diesel` (4.2 V8 TDI) → accepted (added 2026-12-18); petrol trim names (S, Turbo, GTS, E-Hybrid, 3.6) → rejected even when fuel says diesel
- Fuel: diesel only
- Year: >= 2015
- KMs: < 110,000
- Price: <= ₹50L (budget ₹40L after negotiation)
- Location: all India. `state` is derived from location text by `filters.state_for()` (display only, not a filter)

## Tooling Preferences
- Use `gh` (GitHub CLI) for all GitHub operations (PRs, issues, releases) — not raw `git` API calls or curl
- Use `pnpm` over `npm` or `yarn` for any JS/Node package management

## graphify

This project has a graphify knowledge graph at graphify-out/.

Rules:
- Before answering architecture or codebase questions, read graphify-out/GRAPH_REPORT.md for god nodes and community structure
- If graphify-out/wiki/index.md exists, navigate it instead of reading raw files
- For cross-module "how does X relate to Y" questions, prefer `graphify query "<question>"`, `graphify path "<A>" "<B>"`, or `graphify explain "<concept>"` over grep — these traverse the graph's EXTRACTED + INFERRED edges instead of scanning files
- After modifying code files in this session, run `graphify update .` to keep the graph current (AST-only, no API cost)
