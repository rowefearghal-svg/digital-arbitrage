#!/usr/bin/env python3
from datetime import datetime
from src.digital_arbitrage.market_data.store import MarketDataStore
from src.digital_arbitrage.market_data.models import Observation, PriceKind, SourceKind

# Temporary DB path (repo-relative)
DB_PATH = 'tests/tmp_pue_test_dvn1.db'

# Use a fixed entity_id and query metadata so all three observations are for same query/entity
ENTITY_ID = 999999

store = MarketDataStore(DB_PATH)

# Create three Observation objects at prices 80, 100, 140 (same currency)
obs80 = Observation(entity_id=ENTITY_ID, price_amount=80.0, price_currency='USD', price_kind=PriceKind.SALE, observed_at=datetime.utcnow().isoformat(), source_kind=SourceKind.SCRAPE, source_provider='test')
obs100 = Observation(entity_id=ENTITY_ID, price_amount=100.0, price_currency='USD', price_kind=PriceKind.SALE, observed_at=datetime.utcnow().isoformat(), source_kind=SourceKind.SCRAPE, source_provider='test')
obs140 = Observation(entity_id=ENTITY_ID, price_amount=140.0, price_currency='USD', price_kind=PriceKind.SALE, observed_at=datetime.utcnow().isoformat(), source_kind=SourceKind.SCRAPE, source_provider='test')

print('DB_PATH=', DB_PATH)
for o in (obs80, obs100, obs140):
    row_id = store.insert_observation(o)
    print('inserted', {'row_id': row_id, 'entity_id': o.entity_id, 'price': o.price_amount, 'currency': o.price_currency})

# Print confirmation of observations_for_entity
rows = store.observations_for_entity(ENTITY_ID)
print('observations_for_entity count=', len(rows))
for r in rows:
    print(r)

