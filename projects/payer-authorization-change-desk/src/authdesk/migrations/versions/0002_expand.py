import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"


def upgrade() -> None:
    op.add_column("authorizations", sa.Column("units_approved", sa.Integer))
    op.add_column("authorizations", sa.Column("units_used", sa.Integer))


def downgrade() -> None:
    op.drop_column("authorizations", "units_used")
    op.drop_column("authorizations", "units_approved")
