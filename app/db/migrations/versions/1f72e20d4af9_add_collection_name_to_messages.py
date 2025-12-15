"""add collection_name to messages

Revision ID: 1f72e20d4af9
Revises: ed36c0556eec
Create Date: 2025-09-25 17:40:10.165331

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '1f72e20d4af9'
down_revision: Union[str, Sequence[str], None] = 'ed36c0556eec'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
