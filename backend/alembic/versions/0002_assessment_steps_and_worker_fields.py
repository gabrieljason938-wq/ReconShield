"""assessment steps and worker execution fields

Revision ID: 0002_assessment_steps_and_worker_fields
Revises: 0001_initial_schema
Create Date: 2026-11-16 23:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '0002_assessment_steps_worker'
down_revision: Union[str, None] = '0001_initial_schema'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

UUIDType = sa.Uuid(as_uuid=True)


def upgrade() -> None:
    # 1. Add worker execution columns to assessment_jobs
    with op.batch_alter_table('assessment_jobs', schema=None) as batch_op:
        batch_op.add_column(sa.Column('heartbeat_at', sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column('claimed_by', sa.String(length=128), nullable=True))
        batch_op.add_column(
            sa.Column('cancel_requested', sa.Boolean(), server_default=sa.false(), nullable=False)
        )
        batch_op.create_index(batch_op.f('ix_assessment_jobs_claimed_by'), ['claimed_by'], unique=False)
        batch_op.create_index(batch_op.f('ix_assessment_jobs_heartbeat_at'), ['heartbeat_at'], unique=False)

    # 2. Create assessment_steps table
    op.create_table(
        'assessment_steps',
        sa.Column('id', UUIDType, primary_key=True),
        sa.Column('assessment_id', UUIDType, sa.ForeignKey('assessments.id', ondelete='CASCADE'), nullable=False),
        sa.Column('step_key', sa.String(length=64), nullable=False),
        sa.Column('label', sa.String(length=128), nullable=False),
        sa.Column('state', sa.String(length=32), server_default='pending', nullable=False),
        sa.Column('message', sa.Text(), nullable=True),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('finished_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('duration_seconds', sa.Integer(), nullable=True),
        sa.Column('order_index', sa.Integer(), server_default='0', nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint('assessment_id', 'step_key', name='uq_assessment_step_key'),
        sa.CheckConstraint(
            "state IN ('pending', 'in_progress', 'completed', 'failed', 'skipped')",
            name='chk_step_state'
        ),
    )
    with op.batch_alter_table('assessment_steps', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_assessment_steps_assessment_id'), ['assessment_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_assessment_steps_step_key'), ['step_key'], unique=False)


def downgrade() -> None:
    op.drop_table('assessment_steps')
    with op.batch_alter_table('assessment_jobs', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_assessment_jobs_heartbeat_at'))
        batch_op.drop_index(batch_op.f('ix_assessment_jobs_claimed_by'))
        batch_op.drop_column('cancel_requested')
        batch_op.drop_column('claimed_by')
        batch_op.drop_column('heartbeat_at')
