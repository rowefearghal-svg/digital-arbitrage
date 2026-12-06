#!/usr/bin/env python3
"""Seed tests/tmp_pue_test_dvn1.db with three USD ask observations (80, 100, 140).

All rows share one collection run, one task (same query) and one entity.
Run from the repo root: python tests/helpers/seed_temp_db.py
"""

import os
import sys

sys.path.insert(0, os.path.abspath("."))

from src.digital_arbitrage.market_data.models import (  # noqa: E402
    CollectionTask,
    Observation,
    ObservationState,
    PriceKind,
    SourceKind,
)
from src.digital_arbitrage.market_data.store import (  # noqa: E402
    MarketDataStore,
    content_hash,
)

DB_PATH = os.environ.get("PUE_TEST_DB", "tests/tmp_pue_test_dvn1.db")
ENTITY_ID = 999999
RUN_ID = "trial-dvn1-run"
PROVIDER = "test"
QUERY_TEXT = "rtx 4090"
CURRENCY = "USD"
PRICES = (80.0, 100.0, 140.0)
OBSERVED_AT = (
    "2026-12-06T21:00:00+00:00",
    "2026-12-06T21:01:00+00:00",
    "2026-12-06T21:02:00+00:00",
)


def seed(db_path: str = DB_PATH) -> None:
    if os.path.exists(db_path):
        os.remove(db_path)
    print("DB_PATH=", db_path)
    with MarketDataStore(db_path) as store:
        store.start_run(RUN_ID, manifest_id=None, manifest_hash=None, config_json="{}")
        task_id = store.record_task(
            RUN_ID,
            CollectionTask(
                provider=PROVIDER,
                query_id="q-dvn1",
                query_text=QUERY_TEXT,
                endpoint="item_summary/search",
            ),
        )
        # observations.entity_id is a foreign key (PRAGMA foreign_keys = ON),
        # so the entity row must exist; fixed id keeps the test lookup stable.
        with store._conn:
            store._conn.execute(
                "INSERT INTO provider_entities (entity_id, provider, entity_type, "
                "provider_entity_id, title, first_seen_run_id, first_seen_at, "
                "last_seen_at, times_seen, latest_state) "
                "VALUES (?, ?, 'listing', ?, ?, ?, ?, ?, 1, 'active')",
                (
                    ENTITY_ID,
                    PROVIDER,
                    "trial-item-dvn1",
                    "NVIDIA RTX 4090 trial listing",
                    RUN_ID,
                    OBSERVED_AT[0],
                    OBSERVED_AT[-1],
                ),
            )
        for price, observed_at in zip(PRICES, OBSERVED_AT, strict=True):
            obs = Observation(
                entity_id=ENTITY_ID,
                collection_run_id=RUN_ID,
                observed_at=observed_at,
                source_kind=SourceKind.SEARCH,
                state=ObservationState.ACTIVE,
                attributes_json="{}",
                content_hash=content_hash(
                    "{}", state=ObservationState.ACTIVE.value, price=price, currency=CURRENCY
                ),
                parser_version="trial-dvn1-0.1",
                task_id=task_id,
                price_amount=price,
                price_currency=CURRENCY,
                price_kind=PriceKind.ASK,
            )
            row_id = store.insert_observation(obs)
            print(
                "inserted",
                {
                    "row_id": row_id,
                    "entity_id": obs.entity_id,
                    "price": obs.price_amount,
                    "currency": obs.price_currency,
                },
            )
        rows = store.observations_for_entity(ENTITY_ID)
        print("observations_for_entity count=", len(rows))
        for r in rows:
            print(
                {
                    k: r[k]
                    for k in (
                        "observation_id",
                        "entity_id",
                        "task_id",
                        "observed_at",
                        "price_amount",
                        "price_currency",
                        "price_kind",
                        "state",
                    )
                }
            )


if __name__ == "__main__":
    seed()
