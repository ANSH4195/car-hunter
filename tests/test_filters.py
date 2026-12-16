import pytest

from filters import is_valid
from scrapers.base import CarListing


def cayenne(variant: str) -> CarListing:
    return CarListing("Porsche", "Cayenne", variant, 2016, 60000, "Diesel", "Automatic",
                      "", "Delhi", "Delhi", 3_500_000, "", "olx", "")


@pytest.mark.parametrize("variant", [
    "Diesel", "Diesel Platinum Edition", "Platinum Edition Diesel", "Platinum Edition",
    "Base", "Porsche Cayenne, 2017, Diesel", "", "Cayenne diesel, owner's car",
])
def test_v6_diesel_cayenne_accepted(variant):
    assert is_valid(cayenne(variant))


@pytest.mark.parametrize("variant", [
    "S Diesel", "4.2 S Diesel", "Turbo", "GTS", "S", "3.6 S Platinum Edition",
    "E-Hybrid", "S E-Hybrid", "Porsche Cayenne S, 2016, Diesel",
])
def test_v8_or_petrol_cayenne_rejected(variant):
    assert not is_valid(cayenne(variant))
