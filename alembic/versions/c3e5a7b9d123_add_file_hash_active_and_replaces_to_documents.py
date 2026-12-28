"""add file hash, active flag and replaces link to documents

Revision ID: c3e5a7b9d123
Revises: b2d4f6a8c012
Create Date: 2026-12-29 10:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'c3e5a7b9d123'
down_revision: Union[str, Sequence[str], None] = 'b2d4f6a8c012'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        'documents',
        sa.Column('file_hash', sa.String(length=64), nullable=True),
    )
    op.add_column(
        'documents',
        sa.Column(
            'is_active',
            sa.Boolean(),
            server_default=sa.true(),
            nullable=False,
        ),
    )
    op.add_column(
        'documents',
        sa.Column(
            'replaces_document_id', postgresql.UUID(as_uuid=True), nullable=True
        ),
    )
    op.create_foreign_key(
        'fk_documents_replaces_document_id',
        'documents',
        'documents',
        ['replaces_document_id'],
        ['id'],
        ondelete='SET NULL',
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(
        'fk_documents_replaces_document_id', 'documents', type_='foreignkey'
    )
    op.drop_column('documents', 'replaces_document_id')
    op.drop_column('documents', 'is_active')
    op.drop_column('documents', 'file_hash')
