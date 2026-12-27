"""add page_number to document_chunks

Revision ID: a1c3f5e7b901
Revises: 6fe902350bc9
Create Date: 2026-12-28 10:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'a1c3f5e7b901'
down_revision: Union[str, Sequence[str], None] = '6fe902350bc9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        'document_chunks',
        sa.Column('page_number', sa.Integer(), nullable=True),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('document_chunks', 'page_number')
