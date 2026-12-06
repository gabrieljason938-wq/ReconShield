"""target ownership verification columns

Revision ID: 0004_target_ownership_verification
Revises: 0003_request_logs
Create Date: 2026-11-17 20:30:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = '0004_target_ownership_verify'
down_revision: Union[str, None] = '0003_request_logs'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('assessment_targets', schema=None) as batch_op:
        batch_op.add_column(sa.Column('verification_token', sa.String(length=128), nullable=True))
        batch_op.add_column(
            sa.Column('verification_status', sa.String(length=32), server_default='UNVERIFIED', nullable=False)
        )
        batch_op.add_column(sa.Column('verification_method', sa.String(length=32), nullable=True))
        batch_op.add_column(sa.Column('verified_at', sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column('verification_expires_at', sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column('verification_checked_at', sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column('verification_error', sa.Text(), nullable=True))
        batch_op.create_index(batch_op.f('ix_assessment_targets_verification_status'), ['verification_status'], unique=False)


def downgrade() -> None:
    with op.batch_alter_table('assessment_targets', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_assessment_targets_verification_status'))
        batch_op.drop_column('verification_error')
        batch_op.drop_column('verification_checked_at')
        batch_op.drop_column('verification_expires_at')
        batch_op.drop_column('verified_at')
        batch_op.drop_column('verification_method')
        batch_op.drop_column('verification_status')
        batch_op.drop_column('verification_token')
