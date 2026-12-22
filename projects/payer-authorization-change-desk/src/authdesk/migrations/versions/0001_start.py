import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None


def upgrade() -> None:
    op.create_table(
        "members",
        sa.Column("member_id", sa.Text, primary_key=True),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("plan", sa.Text, nullable=False),
    )
    op.create_table(
        "authorizations",
        sa.Column("auth_number", sa.Text, primary_key=True),
        sa.Column("member_id", sa.Text, sa.ForeignKey("members.member_id"), nullable=False),
        sa.Column("cpt", sa.Text, nullable=False),
        sa.Column("status", sa.Text, nullable=False),
        sa.Column("units_remaining", sa.Integer, nullable=False),
        sa.Column("valid_from", sa.Date, nullable=False),
        sa.Column("valid_to", sa.Date, nullable=False),
        sa.CheckConstraint("status IN ('approved','pended','denied')"),
    )
    op.create_index("ix_auth_member_cpt", "authorizations", ["member_id", "cpt", "valid_to"])
    op.create_table(
        "visits",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("member_id", sa.Text, sa.ForeignKey("members.member_id"), nullable=False),
        sa.Column("cpt", sa.Text, nullable=False),
        sa.Column("service", sa.Text, nullable=False),
        sa.Column("visit_date", sa.Date, nullable=False),
        sa.Column("completed", sa.Boolean, nullable=False),
        sa.Column("auth_number", sa.Text),
    )
    op.create_index("ix_visits_auth", "visits", ["auth_number"])
    op.create_table(
        "feed_quarantine",
        sa.Column("auth_number", sa.Text, primary_key=True),
        sa.Column("payload", sa.Text, nullable=False),
        sa.Column("reason", sa.Text, nullable=False),
    )
    op.create_table(
        "audit_log",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("action", sa.Text, nullable=False),
        sa.Column("detail", sa.Text, nullable=False),
    )


def downgrade() -> None:
    for t in ("audit_log", "feed_quarantine", "visits", "authorizations", "members"):
        op.drop_table(t)
