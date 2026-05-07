"""backfill user_nudge_state

Revision ID: 63f5101b343e
Revises: 92e37b7f4c56
Create Date: 2025-12-16 18:57:32.368529

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '63f5101b343e'
down_revision = '92e37b7f4c56'
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        INSERT INTO user_nudge_state (tg_id, step, next_send_at, status, created_at)
        SELECT
            u.tg_id,
            0,
            u.start_at + interval '2 hours',
            'active',
            now()
        FROM "user" u
        WHERE u.start_at IS NOT NULL
        ON CONFLICT (tg_id) DO NOTHING;
    """)


def downgrade():
    pass
