"""request logs table for audited network client

Revision ID: 0003_request_logs
Revises: 0002_assessment_steps_and_worker_fields
Create Date: 2026-11-17 19:40:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '0003_request_logs'
down_revision: Union[str, None] = '0002_assessment_steps_worker'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

UUIDType = sa.Uuid(as_uuid=True)
JSONType = sa.JSON().with_variant(postgresql.JSONB(), 'postgresql')


def upgrade() -> None:
    op.create_table(
        'request_logs',
        sa.Column('id', UUIDType, primary_key=True),
        sa.Column('job_id', UUIDType, sa.ForeignKey('assessment_jobs.id', ondelete='SET NULL'), nullable=True),
        sa.Column('assessment_id', UUIDType, sa.ForeignKey('assessments.id', ondelete='SET NULL'), nullable=True),
        sa.Column('timestamp', sa.DateTime(timezone=True), nullable=False),
        sa.Column('method', sa.String(length=16), nullable=False),
        sa.Column('url', sa.String(length=2048), nullable=False),
        sa.Column('ip_address', sa.String(length=64), nullable=True),
        sa.Column('status_code', sa.Integer(), nullable=True),
        sa.Column('response_bytes', sa.Integer(), server_default='0', nullable=False),
        sa.Column('duration_ms', sa.Float(), server_default='0.0', nullable=False),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('headers', JSONType, nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    with op.batch_alter_table('request_logs', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_request_logs_assessment_id'), ['assessment_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_request_logs_job_id'), ['job_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_request_logs_timestamp'), ['timestamp'], unique=False)


def downgrade() -> None:
    with op.batch_alter_table('request_logs', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_request_logs_timestamp'))
        batch_op.drop_index(batch_op.f('ix_request_logs_job_id'))
        batch_op.drop_index(batch_op.f('ix_request_logs_assessment_id'))
    op.drop_table('request_logs')
