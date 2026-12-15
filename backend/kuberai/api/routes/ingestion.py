"""Ingestion API: template download, upload+mapping, preview/validate, commit.

Rows pass through the frontend between steps (no server-side file storage) —
the client re-sends `rows` + `mapping` on each step, so re-mapping a column
just means a new /transform call, not a re-upload.
"""

from __future__ import annotations

import csv
import io

from fastapi import APIRouter, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from kuberai.ingestion.mapping import Mapping, suggest_mapping
from kuberai.ingestion.parser import ParseError, parse_upload
from kuberai.ingestion.schema import FIELDS
from kuberai.ingestion.service import commit_rows
from kuberai.ingestion.template import generate_csv, generate_xlsx, header_row
from kuberai.ingestion.validate import transform_rows

router = APIRouter(prefix="/api/ingestion", tags=["ingestion"])


@router.get("/schema")
def schema() -> list[dict]:
    """Field specs the frontend needs to render the mapping UI."""
    return [
        {
            "name": f.name, "label": f.label, "required": f.required, "kind": f.kind,
            "enum_values": list(f.enum_values), "in_template": f.in_template,
        }
        for f in FIELDS
    ]


@router.get("/template.csv")
def template_csv() -> StreamingResponse:
    return StreamingResponse(
        io.BytesIO(generate_csv()), media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=kuberai_template.csv"},
    )


@router.get("/template.xlsx")
def template_xlsx() -> StreamingResponse:
    return StreamingResponse(
        io.BytesIO(generate_xlsx()),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=kuberai_template.xlsx"},
    )


class UploadResponse(BaseModel):
    headers: list[str]
    rows: list[dict[str, str]]
    suggested_mapping: Mapping
    row_count: int
    truncated: bool


@router.post("/upload", response_model=UploadResponse)
async def upload(file: UploadFile) -> UploadResponse:
    content = await file.read()
    try:
        headers, rows = parse_upload(file.filename or "upload.csv", content)
    except ParseError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    if not headers:
        raise HTTPException(status_code=400, detail="No columns found in the file.")
    mapping = await suggest_mapping(headers)
    from kuberai.ingestion.parser import MAX_ROWS

    return UploadResponse(
        headers=headers, rows=rows, suggested_mapping=mapping,
        row_count=len(rows), truncated=len(rows) >= MAX_ROWS,
    )


class TransformRequest(BaseModel):
    rows: list[dict[str, str]]
    mapping: Mapping
    # Row index (as string — JSON object keys must be) -> field name -> user-typed
    # value. Lets the preview table fix a single bad cell instead of the whole
    # row being skipped.
    overrides: dict[str, dict[str, str]] = {}


class TransformedRow(BaseModel):
    index: int
    ok: bool
    data: dict | None
    errors: dict[str, str]
    raw: dict[str, str]  # the uploaded row as received; sent back on commit


class TransformResponse(BaseModel):
    rows: list[TransformedRow]
    valid_count: int
    error_count: int


@router.post("/transform", response_model=TransformResponse)
def transform(req: TransformRequest) -> TransformResponse:
    overrides = {int(k): v for k, v in req.overrides.items()}
    results = transform_rows(req.rows, req.mapping, overrides)
    out = [TransformedRow(index=r.index, ok=r.ok, data=r.data, errors=r.errors, raw=r.raw) for r in results]
    return TransformResponse(
        rows=out,
        valid_count=sum(1 for r in out if r.ok),
        error_count=sum(1 for r in out if not r.ok),
    )


@router.post("/reformat")
def reformat(req: TransformRequest) -> StreamingResponse:
    """Download the uploaded file re-written in KuberAI's format (the 'reformatter')."""
    overrides = {int(k): v for k, v in req.overrides.items()}
    results = transform_rows(req.rows, req.mapping, overrides)
    headers = header_row()
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=headers)
    w.writeheader()
    for r in results:
        row = r.data or {}
        w.writerow({h: (row.get(h) or "") for h in headers})
    return StreamingResponse(
        io.BytesIO(buf.getvalue().encode("utf-8-sig")), media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=kuberai_reformatted.csv"},
    )


class CommitRow(BaseModel):
    data: dict  # validated `data` from /transform
    raw: dict[str, str]


class CommitRequest(BaseModel):
    rows: list[CommitRow] = Field(max_length=5000)  # ok rows only
    default_account: str = ""  # for rows with no account of their own
    filename: str | None = None


class CommitResponse(BaseModel):
    ingested: int  # new + merged
    added: int
    merged: int  # confirmed a hand-typed entry instead of adding a second one
    duplicates: int  # already imported earlier


@router.post("/commit", response_model=CommitResponse)
async def commit(req: CommitRequest) -> CommitResponse:
    if not req.rows:
        raise HTTPException(status_code=400, detail="No rows to ingest.")
    result = await commit_rows([(r.data, r.raw) for r in req.rows], req.default_account, req.filename)
    return CommitResponse(
        ingested=result.added + result.merged, added=result.added, merged=result.merged,
        duplicates=result.duplicates,
    )
