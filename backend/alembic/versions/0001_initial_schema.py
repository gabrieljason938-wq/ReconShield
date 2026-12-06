"""initial_schema

Revision ID: 0001_initial_schema
Revises: 
Create Date: 2026-10-22 15:00:00.000000

"""
from typing import Sequence, Union
import uuid
from datetime import datetime, timezone

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = '0001_initial_schema'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Portable types
UUIDType = sa.Uuid(as_uuid=True)
JSONType = sa.JSON().with_variant(postgresql.JSONB(), 'postgresql')


def upgrade() -> None:
    # 1. roles
    op.create_table(
        'roles',
        sa.Column('id', UUIDType, primary_key=True),
        sa.Column('name', sa.String(length=32), nullable=False),
        sa.Column('description', sa.String(length=255), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    with op.batch_alter_table('roles', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_roles_name'), ['name'], unique=True)

    # 2. users
    op.create_table(
        'users',
        sa.Column('id', UUIDType, primary_key=True),
        sa.Column('email', sa.String(length=255), nullable=False),
        sa.Column('password_hash', sa.String(length=255), nullable=False),
        sa.Column('full_name', sa.String(length=255), nullable=False),
        sa.Column('is_active', sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column('is_verified', sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column('last_login_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_users_email'), ['email'], unique=True)

    # 3. user_roles
    op.create_table(
        'user_roles',
        sa.Column('user_id', UUIDType, sa.ForeignKey('users.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('role_id', UUIDType, sa.ForeignKey('roles.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    )

    # 4. assessment_scopes
    op.create_table(
        'assessment_scopes',
        sa.Column('id', UUIDType, primary_key=True),
        sa.Column('pattern', sa.String(length=255), nullable=False),
        sa.Column('owner', sa.String(length=255), nullable=False),
        sa.Column('created_by', UUIDType, sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('verification_status', sa.String(length=32), server_default='VERIFIED', nullable=False),
        sa.Column('scope_token', sa.String(length=128), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "verification_status IN ('VERIFIED', 'PENDING', 'EXPIRED', 'REVOKED')",
            name='chk_scope_verification_status'
        ),
    )
    with op.batch_alter_table('assessment_scopes', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_assessment_scopes_pattern'), ['pattern'], unique=True)

    # 5. assessments
    op.create_table(
        'assessments',
        sa.Column('id', UUIDType, primary_key=True),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('created_by', UUIDType, sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('target_id', UUIDType, nullable=True),
        sa.Column('assessment_type', sa.String(length=32), server_default='BASIC', nullable=False),
        sa.Column('status', sa.String(length=32), server_default='DRAFT', nullable=False),
        sa.Column('authorization_confirmed', sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "assessment_type IN ('BASIC', 'EXTENDED_LAB')",
            name='chk_assessment_type'
        ),
        sa.CheckConstraint(
            "status IN ('DRAFT', 'QUEUED', 'RUNNING', 'COMPLETED', 'FAILED', 'CANCELLED')",
            name='chk_assessment_status'
        ),
    )
    with op.batch_alter_table('assessments', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_assessments_created_by'), ['created_by'], unique=False)
        batch_op.create_index(batch_op.f('ix_assessments_started_at'), ['started_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_assessments_status'), ['status'], unique=False)
        batch_op.create_index(batch_op.f('ix_assessments_target_id'), ['target_id'], unique=False)

    # 6. assessment_targets
    op.create_table(
        'assessment_targets',
        sa.Column('id', UUIDType, primary_key=True),
        sa.Column('assessment_id', UUIDType, sa.ForeignKey('assessments.id', ondelete='CASCADE'), nullable=False),
        sa.Column('url', sa.String(length=512), nullable=False),
        sa.Column('hostname', sa.String(length=255), nullable=False),
        sa.Column('protocol', sa.String(length=16), server_default='https', nullable=False),
        sa.Column('port', sa.Integer(), server_default='443', nullable=False),
        sa.Column('scope_definition', sa.String(length=255), nullable=True),
        sa.Column('authorization_confirmed', sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    with op.batch_alter_table('assessment_targets', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_assessment_targets_assessment_id'), ['assessment_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_assessment_targets_hostname'), ['hostname'], unique=False)

    # 7. assessment_jobs
    op.create_table(
        'assessment_jobs',
        sa.Column('id', UUIDType, primary_key=True),
        sa.Column('assessment_id', UUIDType, sa.ForeignKey('assessments.id', ondelete='CASCADE'), nullable=False),
        sa.Column('status', sa.String(length=32), server_default='QUEUED', nullable=False),
        sa.Column('attempts', sa.Integer(), server_default='0', nullable=False),
        sa.Column('queued_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('finished_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('QUEUED', 'RUNNING', 'COMPLETED', 'FAILED', 'CANCELLED')",
            name='chk_job_status'
        ),
    )
    with op.batch_alter_table('assessment_jobs', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_assessment_jobs_assessment_id'), ['assessment_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_assessment_jobs_status'), ['status'], unique=False)

    # 8. assets
    op.create_table(
        'assets',
        sa.Column('id', UUIDType, primary_key=True),
        sa.Column('asset_type', sa.String(length=32), server_default='SUBDOMAIN', nullable=False),
        sa.Column('hostname', sa.String(length=255), nullable=False),
        sa.Column('ip_address', sa.String(length=64), nullable=True),
        sa.Column('risk_score', sa.Integer(), server_default='0', nullable=False),
        sa.Column('is_in_scope', sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "asset_type IN ('DOMAIN', 'SUBDOMAIN', 'HOST', 'SERVICE')",
            name='chk_asset_type'
        ),
    )
    with op.batch_alter_table('assets', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_assets_asset_type'), ['asset_type'], unique=False)
        batch_op.create_index(batch_op.f('ix_assets_hostname'), ['hostname'], unique=False)
        batch_op.create_index(batch_op.f('ix_assets_ip_address'), ['ip_address'], unique=False)

    # 9. services
    op.create_table(
        'services',
        sa.Column('id', UUIDType, primary_key=True),
        sa.Column('asset_id', UUIDType, sa.ForeignKey('assets.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(length=64), nullable=False),
        sa.Column('port', sa.Integer(), nullable=False),
        sa.Column('protocol', sa.String(length=16), server_default='tcp', nullable=False),
        sa.Column('version', sa.String(length=64), nullable=True),
        sa.Column('banner', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint('asset_id', 'port', 'protocol', name='uq_service_asset_port_protocol'),
    )
    with op.batch_alter_table('services', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_services_asset_id'), ['asset_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_services_port'), ['port'], unique=False)

    # 10. findings
    op.create_table(
        'findings',
        sa.Column('id', UUIDType, primary_key=True),
        sa.Column('assessment_id', UUIDType, sa.ForeignKey('assessments.id', ondelete='CASCADE'), nullable=False),
        sa.Column('asset_id', UUIDType, sa.ForeignKey('assets.id', ondelete='SET NULL'), nullable=True),
        sa.Column('service_id', UUIDType, sa.ForeignKey('services.id', ondelete='SET NULL'), nullable=True),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('severity', sa.String(length=16), nullable=False),
        sa.Column('status', sa.String(length=32), server_default='OPEN', nullable=False),
        sa.Column('confidence', sa.String(length=32), server_default='CONFIRMED', nullable=False),
        sa.Column('cvss_score', sa.Float(), nullable=True),
        sa.Column('evidence', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "severity IN ('CRITICAL', 'HIGH', 'MEDIUM', 'LOW', 'INFO')",
            name='chk_finding_severity'
        ),
        sa.CheckConstraint(
            "status IN ('OPEN', 'ACKNOWLEDGED', 'IN_PROGRESS', 'RESOLVED', 'ACCEPTED_RISK', 'FALSE_POSITIVE')",
            name='chk_finding_status'
        ),
    )
    with op.batch_alter_table('findings', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_findings_assessment_id'), ['assessment_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_findings_asset_id'), ['asset_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_findings_service_id'), ['service_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_findings_severity'), ['severity'], unique=False)
        batch_op.create_index(batch_op.f('ix_findings_status'), ['status'], unique=False)
        batch_op.create_index(batch_op.f('ix_findings_title'), ['title'], unique=False)

    # 11. vulnerability_references
    op.create_table(
        'vulnerability_references',
        sa.Column('id', UUIDType, primary_key=True),
        sa.Column('finding_id', UUIDType, sa.ForeignKey('findings.id', ondelete='CASCADE'), nullable=False),
        sa.Column('cve_id', sa.String(length=32), nullable=True),
        sa.Column('affected_versions', sa.String(length=255), nullable=True),
        sa.Column('reference_url', sa.String(length=512), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    with op.batch_alter_table('vulnerability_references', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_vulnerability_references_cve_id'), ['cve_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_vulnerability_references_finding_id'), ['finding_id'], unique=False)

    # 12. remediations
    op.create_table(
        'remediations',
        sa.Column('id', UUIDType, primary_key=True),
        sa.Column('finding_id', UUIDType, sa.ForeignKey('findings.id', ondelete='CASCADE'), nullable=False),
        sa.Column('assigned_to', UUIDType, sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('due_date', sa.DateTime(timezone=True), nullable=True),
        sa.Column('resolved_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('resolution_notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    with op.batch_alter_table('remediations', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_remediations_assigned_to'), ['assigned_to'], unique=False)
        batch_op.create_index(batch_op.f('ix_remediations_finding_id'), ['finding_id'], unique=False)

    # 13. reports
    op.create_table(
        'reports',
        sa.Column('id', UUIDType, primary_key=True),
        sa.Column('assessment_id', UUIDType, sa.ForeignKey('assessments.id', ondelete='CASCADE'), nullable=False),
        sa.Column('report_number', sa.String(length=64), nullable=False),
        sa.Column('generated_by', UUIDType, sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('summary', sa.Text(), nullable=True),
        sa.Column('findings_summary', JSONType, nullable=True),
        sa.Column('snapshot_data', JSONType, nullable=True),
        sa.Column('download_url', sa.String(length=512), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    with op.batch_alter_table('reports', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_reports_assessment_id'), ['assessment_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_reports_report_number'), ['report_number'], unique=True)

    # 14. notifications
    op.create_table(
        'notifications',
        sa.Column('id', UUIDType, primary_key=True),
        sa.Column('user_id', UUIDType, sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('type', sa.String(length=32), nullable=False),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('message', sa.Text(), nullable=False),
        sa.Column('is_read', sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column('metadata', JSONType, nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "type IN ('ASSESSMENT_COMPLETED', 'ASSESSMENT_FAILED', 'HIGH_RISK_FINDING', 'FINDING_STATUS_UPDATED', 'SYSTEM')",
            name='chk_notification_type'
        ),
    )
    with op.batch_alter_table('notifications', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_notifications_is_read'), ['is_read'], unique=False)
        batch_op.create_index(batch_op.f('ix_notifications_user_id'), ['user_id'], unique=False)

    # 15. audit_logs
    op.create_table(
        'audit_logs',
        sa.Column('id', UUIDType, primary_key=True),
        sa.Column('user_id', UUIDType, sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('action', sa.String(length=64), nullable=False),
        sa.Column('entity_type', sa.String(length=64), nullable=False),
        sa.Column('entity_id', sa.String(length=64), nullable=True),
        sa.Column('metadata', JSONType, nullable=True),
        sa.Column('ip_address', sa.String(length=64), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    )
    with op.batch_alter_table('audit_logs', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_audit_logs_action'), ['action'], unique=False)
        batch_op.create_index(batch_op.f('ix_audit_logs_created_at'), ['created_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_audit_logs_entity_id'), ['entity_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_audit_logs_entity_type'), ['entity_type'], unique=False)
        batch_op.create_index(batch_op.f('ix_audit_logs_user_id'), ['user_id'], unique=False)

    # 16. revoked_tokens
    op.create_table(
        'revoked_tokens',
        sa.Column('id', UUIDType, primary_key=True),
        sa.Column('jti', sa.String(length=128), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    )
    with op.batch_alter_table('revoked_tokens', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_revoked_tokens_expires_at'), ['expires_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_revoked_tokens_jti'), ['jti'], unique=True)

    # ── Idempotent Seed: Standard Roles ──
    roles_table = sa.table(
        'roles',
        sa.column('id', UUIDType),
        sa.column('name', sa.String),
        sa.column('description', sa.String),
        sa.column('created_at', sa.DateTime(timezone=True)),
        sa.column('updated_at', sa.DateTime(timezone=True)),
    )
    now = datetime.now(timezone.utc)
    op.bulk_insert(
        roles_table,
        [
            {
                'id': uuid.UUID('00000000-0000-0000-0000-000000000001'),
                'name': 'ADMIN',
                'description': 'Full administrative access to all assessment tenant controls and user accounts',
                'created_at': now,
                'updated_at': now,
            },
            {
                'id': uuid.UUID('00000000-0000-0000-0000-000000000002'),
                'name': 'ASSESSOR',
                'description': 'Authorized security practitioner with probe launching and remediation triage privileges',
                'created_at': now,
                'updated_at': now,
            },
            {
                'id': uuid.UUID('00000000-0000-0000-0000-000000000003'),
                'name': 'VIEWER',
                'description': 'Read-only stakeholder with dashboard metrics and compliance export privileges',
                'created_at': now,
                'updated_at': now,
            },
        ]
    )


def downgrade() -> None:
    # Drop in strict reverse dependency order
    op.drop_table('revoked_tokens')
    op.drop_table('audit_logs')
    op.drop_table('notifications')
    op.drop_table('reports')
    op.drop_table('remediations')
    op.drop_table('vulnerability_references')
    op.drop_table('findings')
    op.drop_table('services')
    op.drop_table('assets')
    op.drop_table('assessment_jobs')
    op.drop_table('assessment_targets')
    op.drop_table('assessments')
    op.drop_table('assessment_scopes')
    op.drop_table('user_roles')
    op.drop_table('users')
    op.drop_table('roles')
