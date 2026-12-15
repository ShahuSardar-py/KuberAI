"""Alembic environment. The connection is passed in by kuberai.db.migrate."""

from alembic import context

from kuberai.db.models import metadata

context.configure(
    connection=context.config.attributes["connection"], target_metadata=metadata, compare_type=True
)
with context.begin_transaction():
    context.run_migrations()
