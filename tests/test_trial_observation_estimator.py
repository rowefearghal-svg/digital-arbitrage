"""Trial: stored price observations -> ComparableListing -> MarketPriceEstimator.

Test-only adapter. Seeds a temporary SQLite ``MarketDataStore`` (never a
production DB) with ask-price observations and feeds them to the existing
estimator. No network calls, no credentials.

Standalone use (temp DB path required)::

    python tests/test_trial_observation_estimator.py seed DB_PATH
    python tests/test_trial_observation_estimator.py estimate DB_PATH
"""

from __future__ import annotations

import sys
from dataclasses import asdict
from pathlib import Path

from digital_arbitrage.market_data.models import (
    CollectionTask,
    EntityType,
    Observation,
    ObservationState,
    PriceKind,
    ProviderEntity,
    SourceKind,
)
from digital_arbitrage.market_data.store import MarketDataStore, content_hash
from digital_arbitrage.market_pricing import (
    ComparableListing,
    MarketPrice,
    MarketPriceEstimator,
)
from digital_arbitrage.normalization.models import NormalizedListing
from digital_arbitrage.product_scanner import Listing

TRIAL_RUN_ID = "trial-run-1"
TRIAL_PROVIDER = "ebay_browse"
TRIAL_QUERY = "rtx 4090"
TRIAL_CURRENCY = "EUR"
TRIAL_PRICES = (80.0, 100.0, 140.0)
OBSERVED_AT = "2026-12-06T21:00:00+00:00"


def seed_observations(
    db_path: str | Path,
    prices: tuple[float, ...] = TRIAL_PRICES,
    *,
    query_text: str = TRIAL_QUERY,
    currency: str = TRIAL_CURRENCY,
) -> list[int]:
    """Seed one run/task and one distinct entity + ask observation per price."""
    observation_ids: list[int] = []
    with MarketDataStore(db_path) as store:
        store.start_run(TRIAL_RUN_ID, manifest_id=None, manifest_hash=None, config_json="{}")
        task_id = store.record_task(
            TRIAL_RUN_ID,
            CollectionTask(
                provider=TRIAL_PROVIDER,
                query_id="q1",
                query_text=query_text,
                endpoint="item_summary/search",
            ),
        )
        for index, price in enumerate(prices, start=1):
            entity_id = store.upsert_entity(
                ProviderEntity(
                    provider=TRIAL_PROVIDER,
                    entity_type=EntityType.LISTING,
                    provider_entity_id=f"trial-item-{index}",
                    title=f"NVIDIA RTX 4090 trial listing {index}",
                ),
                run_id=TRIAL_RUN_ID,
                observed_at=OBSERVED_AT,
                state=ObservationState.ACTIVE,
            )
            observation_id = store.insert_observation(
                Observation(
                    entity_id=entity_id,
                    collection_run_id=TRIAL_RUN_ID,
                    observed_at=OBSERVED_AT,
                    source_kind=SourceKind.SEARCH,
                    state=ObservationState.ACTIVE,
                    attributes_json="{}",
                    content_hash=content_hash(
                        "{}", state=ObservationState.ACTIVE.value, price=price, currency=currency
                    ),
                    parser_version="trial-0.1",
                    task_id=task_id,
                    price_amount=price,
                    price_currency=currency,
                    price_kind=PriceKind.ASK,
                )
            )
            assert observation_id is not None
            observation_ids.append(observation_id)
    return observation_ids


def comparables_from_store(
    store: MarketDataStore, *, query_text: str, currency: str
) -> list[ComparableListing]:
    """Adapter: latest priced ask observation per entity for a query/currency."""
    rows = store._conn.execute(
        """
        SELECT e.provider, e.provider_entity_id, e.title, e.canonical_url,
               o.price_amount, o.price_currency
        FROM observations o
        JOIN collection_tasks t ON o.task_id = t.task_id
        JOIN provider_entities e ON o.entity_id = e.entity_id
        WHERE t.query_text = ? AND o.price_currency = ?
          AND o.price_kind = ? AND o.price_amount IS NOT NULL
          AND o.observation_id = (
              SELECT o2.observation_id FROM observations o2
              WHERE o2.entity_id = o.entity_id AND o2.price_amount IS NOT NULL
              ORDER BY o2.observed_at DESC, o2.observation_id DESC LIMIT 1
          )
        ORDER BY o.observation_id
        """,
        (query_text, currency, PriceKind.ASK.value),
    ).fetchall()
    comparables: list[ComparableListing] = []
    for row in rows:
        listing = Listing(
            listing_id=row["provider_entity_id"],
            title=row["title"] or row["provider_entity_id"],
            provider=row["provider"],
            url=row["canonical_url"] or "",
            price=float(row["price_amount"]),
            currency=row["price_currency"],
        )
        comparable = ComparableListing.try_from(NormalizedListing.from_listing(listing))
        if comparable is not None:
            comparables.append(comparable)
    return comparables


def estimate_from_store(db_path: str | Path) -> tuple[list[ComparableListing], MarketPrice]:
    with MarketDataStore(db_path) as store:
        comparables = comparables_from_store(store, query_text=TRIAL_QUERY, currency=TRIAL_CURRENCY)
    return comparables, MarketPriceEstimator().estimate(comparables)


def test_seed_creates_three_distinct_observations(tmp_path: Path) -> None:
    db = tmp_path / "trial_market_data.sqlite"
    ids = seed_observations(db)
    assert len(set(ids)) == 3
    with MarketDataStore(db) as store:
        rows = store._conn.execute(
            "SELECT DISTINCT entity_id, price_amount, price_currency FROM observations"
        ).fetchall()
    assert sorted(r["price_amount"] for r in rows) == [80.0, 100.0, 140.0]
    assert {r["price_currency"] for r in rows} == {"EUR"}
    assert len({r["entity_id"] for r in rows}) == 3


def test_adapter_builds_comparables(tmp_path: Path) -> None:
    db = tmp_path / "trial_market_data.sqlite"
    seed_observations(db)
    with MarketDataStore(db) as store:
        comparables = comparables_from_store(store, query_text=TRIAL_QUERY, currency="EUR")
        assert comparables_from_store(store, query_text="other", currency="EUR") == []
        assert comparables_from_store(store, query_text=TRIAL_QUERY, currency="USD") == []
    assert [c.price for c in comparables] == [80.0, 100.0, 140.0]
    assert {c.currency for c in comparables} == {"EUR"}
    assert len({c.listing.listing_id for c in comparables}) == 3


def test_existing_estimator_on_adapter_output(tmp_path: Path) -> None:
    db = tmp_path / "trial_market_data.sqlite"
    seed_observations(db)
    _, result = estimate_from_store(db)
    assert result.estimated_market_price == 100.0
    assert result.median_price == 100.0
    assert result.mean_price == 106.67
    assert result.min_price == 80.0
    assert result.max_price == 140.0
    assert result.comparable_count == 3
    assert result.outliers_removed == 0
    assert result.currency == "EUR"
    assert result.strategy == "median"
    assert result.reliable is True
    assert result.confidence_score == 0.384


def _main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[0] not in {"seed", "estimate"}:
        print(__doc__)
        return 2
    command, db_path = argv
    if command == "seed":
        ids = seed_observations(db_path)
        print(f"seeded observation_ids={ids} prices={list(TRIAL_PRICES)} db={db_path}")
        return 0
    comparables, result = estimate_from_store(db_path)
    print(f"comparables={[(c.listing.listing_id, c.price, c.currency) for c in comparables]}")
    print(f"market_price={asdict(result)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(_main(sys.argv[1:]))
