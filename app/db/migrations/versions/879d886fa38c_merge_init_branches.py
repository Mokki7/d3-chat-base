"""merge init branches

Revision ID: 879d886fa38c
Revises: 9f24fba1fe39
Create Date: 2025-09-26 05:23:16.971913

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '879d886fa38c'
down_revision: Union[str, Sequence[str], None] = '9f24fba1fe39'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
