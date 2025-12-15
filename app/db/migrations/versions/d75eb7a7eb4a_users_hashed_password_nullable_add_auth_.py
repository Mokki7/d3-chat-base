"""users: hashed_password nullable, add auth_provider

Revision ID: d75eb7a7eb4a
Revises: 879d886fa38c
Create Date: 2025-11-05 08:12:47.443057

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd75eb7a7eb4a'
down_revision: Union[str, Sequence[str], None] = '879d886fa38c'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    op.alter_column("users", "hashed_password",
                    existing_type=sa.String(length=255),
                    nullable=True)
    op.add_column("users", sa.Column("auth_provider", sa.String(length=20), nullable=False, server_default="local"))
    op.create_index(op.f("ix_users_auth_provider"), "users", ["auth_provider"], unique=False)
    op.alter_column("users", "auth_provider", server_default=None)



def downgrade():
    conn = op.get_bind()
    conn.execute(sa.text("UPDATE users SET hashed_password='' WHERE hashed_password IS NULL"))

    op.drop_index(op.f("ix_users_auth_provider"), table_name="users")
    op.drop_column("users", "auth_provider")

    op.alter_column("users", "hashed_password",
                    existing_type=sa.String(length=255),
                    nullable=False)
