"""create profiles

Revision ID: 0001
Revises:
"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "profiles",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(), nullable=True),
        sa.Column("phone", sa.String(), nullable=True),
        sa.Column("reminders_enabled", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("has_seen_tour", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["id"], ["auth.users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    # Supabase can also expose tables through its own web API. With row level
    # security on and no policies, only this backend can read the data.
    # Do this for every new table.
    op.execute("alter table profiles enable row level security")
    # The same protection for the table where Alembic tracks migrations.
    op.execute("alter table alembic_version enable row level security")


def downgrade() -> None:
    op.drop_table("profiles")
