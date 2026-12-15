"""The metric store: the single source of truth for every number the dashboard
shows (and, later, what agents and reports read too).

    queries.py   fetches the relevant record and invoice rows for a metric+period
    store.py     pure functions: rows -> a validated metric value (deterministic,
                 unit-testable with plain dicts, no DB)
    snapshots.py the cache in front of store.py, backed by `metric_snapshots`
                 (see kuberai.db.models) — GET /api/metrics/dashboard reads
                 through this, never calls store.py directly
"""
