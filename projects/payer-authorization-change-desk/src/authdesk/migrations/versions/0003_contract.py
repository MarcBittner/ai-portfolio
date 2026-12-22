from alembic import op

revision = "0003"
down_revision = "0002"


def upgrade() -> None:
    op.alter_column("authorizations", "units_approved", nullable=False)
    op.alter_column("authorizations", "units_used", nullable=False)
    op.drop_column("authorizations", "units_remaining")


def downgrade() -> None:
    op.execute("ALTER TABLE authorizations ADD COLUMN units_remaining integer")
    op.execute("UPDATE authorizations SET units_remaining = units_approved - units_used")
    op.alter_column("authorizations", "units_remaining", nullable=False)
    op.alter_column("authorizations", "units_approved", nullable=True)
    op.alter_column("authorizations", "units_used", nullable=True)
