"""Remember how a person wants to be reminded."""


def upgrade(op):
    op.execute("ALTER TABLE appointments ADD COLUMN reminder_channel text")


def downgrade(op):
    op.execute("ALTER TABLE appointments DROP COLUMN IF EXISTS reminder_channel")
