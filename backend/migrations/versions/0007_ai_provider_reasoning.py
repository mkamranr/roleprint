"""ai provider reasoning level

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-30 10:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0007'
down_revision: Union[str, None] = '0006'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('ai_providers', schema=None) as batch_op:
        batch_op.add_column(sa.Column('reasoning', sa.String(length=10), nullable=False, server_default='auto'))


def downgrade() -> None:
    with op.batch_alter_table('ai_providers', schema=None) as batch_op:
        batch_op.drop_column('reasoning')
