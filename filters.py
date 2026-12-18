import re
from typing import Callable

from scrapers.base import CarListing

# Target: 6-cylinder diesels, plus the Cayenne S Diesel (4.2 V8 TDI).
#   BMW X3 / X4      — xDrive30d only (20d is a 4-cylinder; 30i/M40i are petrol)
#   Porsche Macan    — S Diesel (3.0 V6); the only diesel Macan sold in India
#   Porsche Cayenne  — Diesel / Platinum Edition Diesel (3.0 V6) and S Diesel (4.2 V8 TDI);
#                      NOT petrol trims (S, Turbo, GTS, E-Hybrid, 3.6) mislabelled as diesel
#
# Each rule: (make, model prefix, variant check). The variant check receives the
# lower-cased variant text (falling back to the listing title for sources with no
# variant field, e.g. OLX) and returns True if the car is a wanted diesel.

_BMW_30D   = re.compile(r"(?<![\d.])(30\s*d|3\.0\s*d)(?![a-z0-9])")
# "S Diesel" = 4.2 V8 TDI (wanted). Any other standalone "S" is the petrol S, and
# Turbo/GTS/Hybrid/3.6 are petrol trims. OLX sellers pick these from a dropdown
# while setting fuel=Diesel, so the variant text is checked even when fuel says diesel.
_S_DIESEL      = re.compile(r"(?<![a-z0-9'’])s\s+diesel")
_PETROL_TRIM   = re.compile(r"(?<![a-z0-9'’])s(?![a-z0-9])|turbo|gts|hybrid|3\.6")


def _is_bmw_30d(text: str) -> bool:
    return bool(_BMW_30D.search(text.replace("-", " ")))


def _is_diesel_cayenne(text: str) -> bool:
    # Variant is often just "Diesel", "Base" or blank; reject only clear petrol trims.
    return bool(_S_DIESEL.search(text)) or not _PETROL_TRIM.search(text)


TARGETS: list[tuple[str, str, Callable[[str], bool]]] = [
    ("bmw",     "x3",      _is_bmw_30d),
    ("bmw",     "x4",      _is_bmw_30d),
    ("porsche", "macan",   lambda _: True),   # fuel=diesel already implies S Diesel
    ("porsche", "cayenne", _is_diesel_cayenne),
]

TARGET_MAKES = sorted({make for make, _, _ in TARGETS})

# Search is all-India; state is derived from the listing's location text for
# display/filtering only (it is not a validity criterion).
STATES = [
    "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh", "Goa",
    "Gujarat", "Haryana", "Himachal Pradesh", "Jharkhand", "Karnataka", "Kerala",
    "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya", "Mizoram", "Nagaland",
    "Odisha", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana", "Tripura",
    "Uttar Pradesh", "Uttarakhand", "West Bengal", "Delhi", "Chandigarh",
    "Jammu and Kashmir", "Puducherry",
]

CITY_STATE: dict[str, str] = {
    # Karnataka
    "bangalore": "Karnataka", "bengaluru": "Karnataka", "mysore": "Karnataka",
    "mysuru": "Karnataka", "mangalore": "Karnataka", "mangaluru": "Karnataka",
    "hubli": "Karnataka", "belgaum": "Karnataka",
    # Madhya Pradesh
    "bhopal": "Madhya Pradesh", "indore": "Madhya Pradesh",
    "gwalior": "Madhya Pradesh", "jabalpur": "Madhya Pradesh",
    # Delhi-NCR
    "delhi": "Delhi", "new delhi": "Delhi", "gurgaon": "Haryana", "gurugram": "Haryana",
    "faridabad": "Haryana", "noida": "Uttar Pradesh", "ghaziabad": "Uttar Pradesh",
    # Other metros / large markets
    "mumbai": "Maharashtra", "navi mumbai": "Maharashtra", "thane": "Maharashtra",
    "pune": "Maharashtra", "nagpur": "Maharashtra", "nashik": "Maharashtra",
    "chennai": "Tamil Nadu", "coimbatore": "Tamil Nadu", "erode": "Tamil Nadu",
    "madurai": "Tamil Nadu", "salem": "Tamil Nadu", "tiruppur": "Tamil Nadu",
    "hyderabad": "Telangana", "secunderabad": "Telangana",
    "kolkata": "West Bengal", "ahmedabad": "Gujarat", "surat": "Gujarat",
    "vadodara": "Gujarat", "rajkot": "Gujarat",
    "jaipur": "Rajasthan", "udaipur": "Rajasthan",
    "lucknow": "Uttar Pradesh", "kanpur": "Uttar Pradesh",
    "chandigarh": "Chandigarh", "mohali": "Punjab", "ludhiana": "Punjab",
    "jalandhar": "Punjab", "amritsar": "Punjab",
    "kochi": "Kerala", "ernakulam": "Kerala", "thiruvananthapuram": "Kerala",
    "trivandrum": "Kerala", "kozhikode": "Kerala", "calicut": "Kerala", "thrissur": "Kerala",
    "raipur": "Chhattisgarh", "bhubaneswar": "Odisha", "patna": "Bihar",
    "ranchi": "Jharkhand", "guwahati": "Assam", "dehradun": "Uttarakhand",
    "goa": "Goa", "panaji": "Goa", "visakhapatnam": "Andhra Pradesh",
    "vijayawada": "Andhra Pradesh",
}


def state_for(location: str) -> str:
    """Best-effort state from free-text location ("Gurgaon", "Kochi Ernakulam Kerala")."""
    text = (location or "").lower()
    if not text:
        return ""
    for state in STATES:
        if state.lower() in text:
            return state
    head = text.split(",")[0].strip()
    if head in CITY_STATE:
        return CITY_STATE[head]
    for city, state in CITY_STATE.items():
        if re.search(rf"\b{re.escape(city)}\b", text):
            return state
    return ""

MIN_YEAR   = 2015
MAX_KMS    = 110_000
MAX_PRICE  = 5_000_000   # ₹50L ceiling; target budget ₹40L after negotiation
FUEL       = "diesel"


def _norm_make(make: str) -> str:
    return make.lower().strip()


def is_valid(car: CarListing) -> bool:
    if car.fuel.lower().strip() != FUEL:
        return False
    if car.year < MIN_YEAR:
        return False
    if car.kms >= MAX_KMS:
        return False
    if car.price > MAX_PRICE:
        return False

    make  = _norm_make(car.make)
    model = car.model.lower().strip()
    text  = (car.variant or "").lower()

    for t_make, t_model, variant_ok in TARGETS:
        if make == t_make and (model == t_model or model.startswith(t_model)):
            return variant_ok(text)
    return False
