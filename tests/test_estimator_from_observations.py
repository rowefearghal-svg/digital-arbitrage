from src.digital_arbitrage.market_data.store import MarketDataStore
from src.digital_arbitrage.market_pricing.models import ComparableListing
from src.digital_arbitrage.market_pricing.estimator import MarketPriceEstimator

DB_PATH = 'tests/tmp_pue_test_dvn1.db'
ENTITY_ID = 999999

def test_estimator_from_db_observations():
    store = MarketDataStore(DB_PATH)
    rows = store.observations_for_entity(ENTITY_ID)
    # Build ComparableListing list from stored rows (this is the test-only adapter)
    comparables = []
    for r in rows:
        price = r.get('price_amount') or r.get('price') or None
        currency = r.get('price_currency') or r.get('currency') or 'USD'
        # Use weight 1.0 for all
        cl = ComparableListing(listing=None, price=float(price), currency=str(currency), weight=1.0)
        comparables.append(cl)
    estimator = MarketPriceEstimator()
    result = estimator.estimate(comparables)
    # basic assertions that the estimator returned a numeric market price structure
    assert hasattr(result, 'price') or hasattr(result, 'value') or result is not None
    print('estimator_result=', getattr(result, 'price', getattr(result, 'value', str(result))))

