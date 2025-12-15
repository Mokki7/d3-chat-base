"""add role_id to users and backfill

Revision ID: 685edff7ade0
Revises: f4b1ed558a68
Create Date: 2025-09-23 10:38:20.654550

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '685edff7ade0'
down_revision: Union[str, Sequence[str], None] = 'f4b1ed558a68'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
