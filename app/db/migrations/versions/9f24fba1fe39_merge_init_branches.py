"""merge init branches

Revision ID: 9f24fba1fe39
Revises: 3cc290a8cc84, af2ebaef61c4
Create Date: 2025-09-26 05:16:42.767356

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '9f24fba1fe39'
down_revision: Union[str, Sequence[str], None] = ('3cc290a8cc84', 'af2ebaef61c4')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
