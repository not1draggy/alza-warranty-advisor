"""Allow analysis figures to be unknown.

The economics and risk columns were NOT NULL, so an analysis that could not
determine a figure had to store 0. That reads back as "the repair is free and the
failure never happens" — the strongest possible claim, recorded precisely when
there was no basis for one. They are nullable now, and NULL means unknown.

Revision ID: 0002_unknown_is_not_zero
Revises: 0001_initial_schema
"""

import sqlalchemy as sa
from alembic import op

revision = "0002_unknown_is_not_zero"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None

_COLUMNS = (
    "expected_repair_cost",
    "average_repair_cost",
    "worst_case_repair_cost",
    "failure_probability",
    "risk_score",
)


def upgrade() -> None:
    for column in _COLUMNS:
        op.alter_column("analyses", column, existing_type=sa.Float(), nullable=True)


def downgrade() -> None:
    # Rows recorded as unknown have no honest numeric value; 0 is what the old
    # schema forced and is the only thing that fits it again.
    for column in _COLUMNS:
        op.execute(sa.text(f"UPDATE analyses SET {column} = 0 WHERE {column} IS NULL"))
        op.alter_column("analyses", column, existing_type=sa.Float(), nullable=False)
