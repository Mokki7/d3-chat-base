"""seed roles admin/user, unique role name, set default for users

Revision ID: aada444c9939
Revises: d75eb7a7eb4a
Create Date: 2025-11-05 09:11:14.000089

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'aada444c9939'
down_revision: Union[str, Sequence[str], None] = 'd75eb7a7eb4a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    try:
        op.create_unique_constraint("uq_roles_name", "roles", ["name"])
    except Exception:
        pass

    conn = op.get_bind()

    ADMIN_ID = "00000000-0000-0000-0000-00000000admn"
    USER_ID  = "00000000-0000-0000-0000-00000000user"

    conn.execute(sa.text("""
        INSERT INTO roles (id, name, collection_name, description)
        SELECT :id, 'admin', 'system', 'Administrator role'
        WHERE NOT EXISTS (SELECT 1 FROM roles WHERE name = 'admin')
    """), {"id": ADMIN_ID})

    conn.execute(sa.text("""
        INSERT INTO roles (id, name, collection_name, description)
        SELECT :id, 'user', 'system', 'Default user role'
        WHERE NOT EXISTS (SELECT 1 FROM roles WHERE name = 'user')
    """), {"id": USER_ID})

    conn.execute(sa.text("""
        UPDATE users u
        SET role_id = r.id
        FROM roles r
        WHERE r.name = 'user' AND u.role_id IS NULL
    """))

def downgrade():
    try:
        op.drop_constraint("uq_roles_name", "roles", type_="unique")
    except Exception:
        pass
