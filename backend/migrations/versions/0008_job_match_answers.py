"""job-match answers, skill aliases, job posting link, resume-only answers

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-30 12:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import Text
from sqlalchemy.dialects import postgresql


revision: str = '0008'
down_revision: Union[str, None] = '0007'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _json():
    return sa.JSON().with_variant(postgresql.JSONB(astext_type=Text()), 'postgresql')


def upgrade() -> None:
    # Other names job ads use for a skill ("GenAI" for "Generative AI"), used by Job Match.
    with op.batch_alter_table('skills', schema=None) as batch_op:
        batch_op.add_column(sa.Column('aliases', sa.String(length=255), server_default='', nullable=False))

    # The job posting link (shown, never fetched) and the "Do you have this experience?" answers.
    with op.batch_alter_table('job_analyses', schema=None) as batch_op:
        batch_op.add_column(sa.Column('source_url', sa.String(length=500), server_default='', nullable=False))
        batch_op.add_column(sa.Column('answers', _json(), server_default='{}', nullable=False))

    # Which job a tailored resume was made for, and the answers used for that resume only.
    with op.batch_alter_table('resumes', schema=None) as batch_op:
        batch_op.add_column(sa.Column('job_analysis_id', sa.Uuid(), nullable=True))
        batch_op.add_column(sa.Column('job_answers', _json(), server_default='[]', nullable=False))
        batch_op.create_index(batch_op.f('ix_resumes_job_analysis_id'), ['job_analysis_id'], unique=False)


def downgrade() -> None:
    with op.batch_alter_table('resumes', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_resumes_job_analysis_id'))
        batch_op.drop_column('job_answers')
        batch_op.drop_column('job_analysis_id')

    with op.batch_alter_table('job_analyses', schema=None) as batch_op:
        batch_op.drop_column('answers')
        batch_op.drop_column('source_url')

    with op.batch_alter_table('skills', schema=None) as batch_op:
        batch_op.drop_column('aliases')
