"""cve_cache table for offline vulnerability matching

Revision ID: 0005_cve_cache
Revises: 0004_target_ownership_verification
Create Date: 2026-11-21 16:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0005_cve_cache'
down_revision: Union[str, None] = '0004_target_ownership_verify'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

UUIDType = sa.Uuid(as_uuid=True)


def upgrade() -> None:
    op.create_table(
        'cve_cache',
        sa.Column('id', UUIDType, primary_key=True),
        sa.Column('cve_id', sa.String(length=32), nullable=False),
        sa.Column('vendor', sa.String(length=64), nullable=False),
        sa.Column('product', sa.String(length=64), nullable=False),
        sa.Column('cpe_prefix', sa.String(length=255), nullable=False),
        sa.Column('version_start_including', sa.String(length=64), nullable=True),
        sa.Column('version_start_excluding', sa.String(length=64), nullable=True),
        sa.Column('version_end_including', sa.String(length=64), nullable=True),
        sa.Column('version_end_excluding', sa.String(length=64), nullable=True),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('cvss_score', sa.Float(), nullable=True),
        sa.Column('severity', sa.String(length=16), server_default='MEDIUM', nullable=False),
        sa.Column('is_cisa_kev', sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column('epss_score', sa.Float(), nullable=True),
        sa.Column('last_modified_date', sa.DateTime(timezone=True), nullable=True),
        sa.Column('data_snapshot_date', sa.DateTime(timezone=True), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    with op.batch_alter_table('cve_cache', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_cve_cache_cpe_prefix'), ['cpe_prefix'], unique=False)
        batch_op.create_index(batch_op.f('ix_cve_cache_cve_id'), ['cve_id'], unique=True)
        batch_op.create_index(batch_op.f('ix_cve_cache_product'), ['product'], unique=False)
        batch_op.create_index(batch_op.f('ix_cve_cache_vendor'), ['vendor'], unique=False)
        batch_op.create_index('ix_cve_cache_vendor_product', ['vendor', 'product'], unique=False)


def downgrade() -> None:
    with op.batch_alter_table('cve_cache', schema=None) as batch_op:
        batch_op.drop_index('ix_cve_cache_vendor_product')
        batch_op.drop_index(batch_op.f('ix_cve_cache_vendor'))
        batch_op.drop_index(batch_op.f('ix_cve_cache_product'))
        batch_op.drop_index(batch_op.f('ix_cve_cache_cve_id'))
        batch_op.drop_index(batch_op.f('ix_cve_cache_cpe_prefix'))

    op.drop_table('cve_cache')
