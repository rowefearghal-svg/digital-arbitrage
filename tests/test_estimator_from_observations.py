import os

from src.digital_arbitrage.market_data.store import MarketDataStore
from src.digital_arbitrage.market_pricing.estimator import MarketPriceEstimator
from src.digital_arbitrage.market_pricing.models import ComparableListing
from src.digital_arbitrage.normalization.models import NormalizedListing
from src.digital_arbitrage.product_scanner.models import Listing

DB_PATH = os.environ.get("PUE_TEST_DB", "tests/tmp_pue_test_dvn1.db")
ENTITY_ID = 999999


def comparables_from_rows(rows: list[dict]) -> list[ComparableListing]:
    """Test-only adapter: stored observation rows -> ComparableListing."""
    comparables = []
    for r in rows:
        if r["price_amount"] is None:
            continue
        listing = Listing(
            listing_id=f"obs-{r['observation_id']}",
            title=f"entity {r['entity_id']}",
            provider="test",
            url="",
            price=float(r["price_amount"]),
            currency=r["price_currency"],
        )
        comparable = ComparableListing.try_from(NormalizedListing.from_listing(listing))
        if comparable is not None:
            comparables.append(comparable)
    return comparables


def test_estimator_from_db_observations() -> None:
    with MarketDataStore(DB_PATH) as store:
        rows = store.observations_for_entity(ENTITY_ID)
    assert len(rows) == 3, f"expected 3 seeded rows in {DB_PATH}, got {len(rows)}"
    comparables = comparables_from_rows(rows)
    assert sorted(c.price for c in comparables) == [80.0, 100.0, 140.0]
    assert {c.currency for c in comparables} == {"USD"}

    result = MarketPriceEstimator().estimate(comparables)
    print("estimator_result=", result)
    assert result.estimated_market_price == 100.0
    assert result.median_price == 100.0
    assert result.mean_price == 106.67
    assert (result.min_price, result.max_price) == (80.0, 140.0)
    assert result.comparable_count == 3
    assert result.currency == "USD"
    assert result.strategy == "median"
    assert result.outliers_removed == 0
    assert result.reliable is True
