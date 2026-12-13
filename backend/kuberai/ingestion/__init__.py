"""CSV/XLSX ingestion: the on-ramp from a firm's spreadsheets into KuberAI records.

Pipeline, shared by all three UI flows (template, reformatter, ingestor):

    parse(file) -> headers + raw rows
    suggest_mapping(headers) -> header -> schema field
    transform(raw rows, mapping) -> validated rows + per-row errors
    commit(valid rows) -> insert into Postgres
"""
