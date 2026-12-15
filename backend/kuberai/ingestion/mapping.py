"""Suggest a mapping from an uploaded file's headers to KuberAI schema fields.

Heuristic first (exact/fuzzy alias match — fast, free, deterministic). Any
schema field still unmapped after that falls back to one LLM call (role=fast)
that only sees the leftover headers, so it stays cheap and its mistakes are
easy for the user to spot and fix in the mapping UI.
"""

from __future__ import annotations

import difflib
import json
import logging
import re

from kuberai.ingestion.schema import FIELDS

logger = logging.getLogger(__name__)

Mapping = dict[str, str]  # schema field name -> uploaded header


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def heuristic_mapping(headers: list[str], fields=FIELDS) -> Mapping:
    norm_headers = {h: _norm(h) for h in headers}
    mapping: Mapping = {}
    used: set[str] = set()

    for f in fields:
        alias_norms = {_norm(a) for a in (*f.aliases, f.name, f.label)}
        # exact match first
        hit = next((h for h, n in norm_headers.items() if h not in used and n in alias_norms), None)
        if not hit:
            # fuzzy match against the header pool
            candidates = [h for h in headers if h not in used]
            close = difflib.get_close_matches(
                f.label.lower(), [norm_headers[h] for h in candidates], n=1, cutoff=0.78,
            ) or difflib.get_close_matches(
                f.name, [norm_headers[h] for h in candidates], n=1, cutoff=0.78,
            )
            if close:
                hit = next(h for h in candidates if norm_headers[h] == close[0])
        if hit:
            mapping[f.name] = hit
            used.add(hit)
    return mapping


async def suggest_mapping(
    headers: list[str], use_llm_fallback: bool = True, fields=FIELDS
) -> Mapping:
    mapping = heuristic_mapping(headers, fields)
    unmapped_fields = [f for f in fields if f.name not in mapping]
    unmapped_headers = [h for h in headers if h not in mapping.values()]
    if use_llm_fallback and unmapped_fields and unmapped_headers:
        try:
            llm_guess = await _llm_mapping(unmapped_headers, unmapped_fields)
            for field_name, header in llm_guess.items():
                if header in unmapped_headers and field_name not in mapping:
                    mapping[field_name] = header
        except Exception:
            logger.warning("LLM mapping fallback failed; keeping heuristic mapping", exc_info=True)
    return mapping


async def _llm_mapping(headers: list[str], fields: list) -> dict[str, str]:
    from kuberai.llm import ModelRole, acomplete

    field_desc = "\n".join(f"- {f.name}: {f.label}" for f in fields)
    prompt = (
        "Map each spreadsheet column header to the single best-fitting field below, "
        "or omit it if none fit. Reply with ONLY a JSON object of field_name -> header, "
        "no prose.\n\nFields:\n" + field_desc + "\n\nHeaders: " + json.dumps(headers)
    )
    text = await acomplete([{"role": "user", "content": prompt}], role=ModelRole.FAST)
    match = re.search(r"\{.*\}", text, re.DOTALL)
    return json.loads(match.group(0)) if match else {}
