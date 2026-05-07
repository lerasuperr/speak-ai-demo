"""fix user.start_at backfill from start_date

Revision ID: 92e37b7f4c56
Revises: 38753d31b93b
Create Date: 2025-12-16 15:51:34.297849

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '92e37b7f4c56'
down_revision = '38753d31b93b'
branch_labels = None
depends_on = None


def upgrade():
    pass


def downgrade():
    pass
