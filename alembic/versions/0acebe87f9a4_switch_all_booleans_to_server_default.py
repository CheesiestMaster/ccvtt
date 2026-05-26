"""switch all booleans to server_default

Revision ID: 0acebe87f9a4
Revises: f0e615e5b3a7
Create Date: 2026-04-09 22:17:42.493631

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0acebe87f9a4'
down_revision: Union[str, Sequence[str], None] = 'f0e615e5b3a7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column('users', 'is_bot',
        server_default='false',
        existing_type=sa.Boolean(),
        nullable=False,
    )
    op.alter_column('users', 'is_admin',
        server_default='false',
        existing_type=sa.Boolean(),
        nullable=False,
    )
    op.alter_column('users', 'is_blocked',
        server_default='false',
        existing_type=sa.Boolean(),
        nullable=False,
    )
    op.alter_column('rooms', 'is_active',
        server_default='true',
        existing_type=sa.Boolean(),
        nullable=False,
    )


def downgrade() -> None:
    op.alter_column('users', 'is_bot',
        server_default=None,
        existing_type=sa.Boolean(),
        nullable=False,
    )
    op.alter_column('users', 'is_admin',
        server_default=None,
        existing_type=sa.Boolean(),
        nullable=False,
    )
    op.alter_column('users', 'is_blocked',
        server_default=None,
        existing_type=sa.Boolean(),
        nullable=False,
    )
    op.alter_column('rooms', 'is_active',
        server_default=None,
        existing_type=sa.Boolean(),
        nullable=False,
    )
