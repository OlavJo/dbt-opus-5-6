"""Where the simulated source systems land their data. Three units, three different layouts,
because landing databases are designed by others and seldom look alike."""

from dataclasses import dataclass


@dataclass(frozen=True)
class LandingPlace:
    unit: str
    database: str  # without the environment prefix
    schema: str


LANDING_PLACES = (
    LandingPlace("shop", "LANDING_SHOP", "ECOMMERCE"),
    LandingPlace("crm", "LEGACY_CRM", "DBO"),
    LandingPlace("wms", "LANDING_WMS", "WMS_EXPORT"),
)


def place(unit: str) -> LandingPlace:
    return next(p for p in LANDING_PLACES if p.unit == unit)
