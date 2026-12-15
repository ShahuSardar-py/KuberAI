"""Compliance and anomaly alerts.

Two layers, deliberately separate:
- `rules`: a deterministic engine over the records. It alone decides whether an alert exists.
- `analysis`: an LLM that reads an alert the engine already raised and explains it. It never
  raises, hides or re-ranks alerts, so a model slip can only make an explanation worse, not
  lose a finding.
`service` runs the engine on the records no scan has seen yet, stores the findings, and queues
the LLM for the newest ones.
"""
