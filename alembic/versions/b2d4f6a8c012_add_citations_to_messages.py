"""add citations to messages

Revision ID: b2d4f6a8c012
Revises: a1c3f5e7b901
Create Date: 2026-12-28 10:05:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'b2d4f6a8c012'
down_revision: Union[str, Sequence[str], None] = 'a1c3f5e7b901'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        'messages',
        sa.Column('citations', postgresql.JSONB(), nullable=True),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('messages', 'citations')
