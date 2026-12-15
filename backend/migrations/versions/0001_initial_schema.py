"""initial schema

Revision ID: 0001
Revises: 
"""
from alembic import op
import sqlalchemy as sa


TENANT_TABLES = ['accounts', 'signup_events', 'devices', 'login_events', 'otp_challenges',
                 'trial_subscriptions', 'sharing_cases', 'outcomes']

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('accounts',
    sa.Column('id', sa.String(), nullable=False),
    sa.Column('email', sa.String(), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=True),
    sa.Column('access_state', sa.String(), nullable=True),
    sa.Column('tenant_id', sa.String(), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', 'email', name='uq_accounts_tenant_email')
    )
    op.create_index(op.f('ix_accounts_email'), 'accounts', ['email'], unique=False)
    op.create_index(op.f('ix_accounts_tenant_id'), 'accounts', ['tenant_id'], unique=False)
    op.create_table('app_settings',
    sa.Column('key', sa.String(), nullable=False),
    sa.Column('value', sa.String(), nullable=True),
    sa.PrimaryKeyConstraint('key')
    )
    op.create_table('audit_log',
    sa.Column('id', sa.String(), nullable=False),
    sa.Column('tenant_id', sa.String(), nullable=True),
    sa.Column('actor', sa.String(), nullable=True),
    sa.Column('action', sa.String(), nullable=True),
    sa.Column('detail', sa.JSON(), nullable=True),
    sa.Column('created_at', sa.DateTime(), nullable=True),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_audit_log_action'), 'audit_log', ['action'], unique=False)
    op.create_index(op.f('ix_audit_log_created_at'), 'audit_log', ['created_at'], unique=False)
    op.create_index(op.f('ix_audit_log_tenant_id'), 'audit_log', ['tenant_id'], unique=False)
    op.create_table('outcomes',
    sa.Column('id', sa.String(), nullable=False),
    sa.Column('signup_event_id', sa.String(), nullable=False),
    sa.Column('label', sa.String(), nullable=False),
    sa.Column('note', sa.String(), nullable=True),
    sa.Column('created_at', sa.DateTime(), nullable=True),
    sa.Column('tenant_id', sa.String(), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_outcomes_signup_event_id'), 'outcomes', ['signup_event_id'], unique=False)
    op.create_index(op.f('ix_outcomes_tenant_id'), 'outcomes', ['tenant_id'], unique=False)
    op.create_table('tenants',
    sa.Column('id', sa.String(), nullable=False),
    sa.Column('name', sa.String(), nullable=False),
    sa.Column('shadow_mode', sa.Boolean(), nullable=True),
    sa.Column('retention_days', sa.Integer(), nullable=True),
    sa.Column('active', sa.Boolean(), nullable=True),
    sa.Column('created_at', sa.DateTime(), nullable=True),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('trial_subscriptions',
    sa.Column('id', sa.String(), nullable=False),
    sa.Column('email', sa.String(), nullable=True),
    sa.Column('fingerprint', sa.String(), nullable=True),
    sa.Column('ip_address', sa.String(), nullable=True),
    sa.Column('risk_score', sa.Float(), nullable=True),
    sa.Column('decision', sa.String(), nullable=True),
    sa.Column('reasons', sa.JSON(), nullable=True),
    sa.Column('status', sa.String(), nullable=True),
    sa.Column('challenge_code', sa.String(), nullable=True),
    sa.Column('challenge_expires_at', sa.DateTime(), nullable=True),
    sa.Column('paypal_subscription_id', sa.String(), nullable=True),
    sa.Column('paypal_payer_id', sa.String(), nullable=True),
    sa.Column('paypal_payer_email', sa.String(), nullable=True),
    sa.Column('created_at', sa.DateTime(), nullable=True),
    sa.Column('tenant_id', sa.String(), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_trial_subscriptions_created_at'), 'trial_subscriptions', ['created_at'], unique=False)
    op.create_index(op.f('ix_trial_subscriptions_email'), 'trial_subscriptions', ['email'], unique=False)
    op.create_index(op.f('ix_trial_subscriptions_paypal_payer_id'), 'trial_subscriptions', ['paypal_payer_id'], unique=False)
    op.create_index(op.f('ix_trial_subscriptions_paypal_subscription_id'), 'trial_subscriptions', ['paypal_subscription_id'], unique=False)
    op.create_index(op.f('ix_trial_subscriptions_tenant_id'), 'trial_subscriptions', ['tenant_id'], unique=False)
    op.create_table('api_keys',
    sa.Column('id', sa.String(), nullable=False),
    sa.Column('tenant_id', sa.String(), nullable=False),
    sa.Column('key_hash', sa.String(), nullable=False),
    sa.Column('prefix', sa.String(), nullable=False),
    sa.Column('label', sa.String(), nullable=True),
    sa.Column('created_at', sa.DateTime(), nullable=True),
    sa.Column('revoked_at', sa.DateTime(), nullable=True),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_api_keys_key_hash'), 'api_keys', ['key_hash'], unique=True)
    op.create_index(op.f('ix_api_keys_tenant_id'), 'api_keys', ['tenant_id'], unique=False)
    op.create_table('devices',
    sa.Column('id', sa.String(), nullable=False),
    sa.Column('account_id', sa.String(), nullable=True),
    sa.Column('fingerprint', sa.String(), nullable=True),
    sa.Column('label', sa.String(), nullable=True),
    sa.Column('trust_score', sa.Float(), nullable=True),
    sa.Column('first_seen_ip', sa.String(), nullable=True),
    sa.Column('last_seen_ip', sa.String(), nullable=True),
    sa.Column('is_trusted', sa.Boolean(), nullable=True),
    sa.Column('created_at', sa.DateTime(), nullable=True),
    sa.Column('last_seen_at', sa.DateTime(), nullable=True),
    sa.Column('tenant_id', sa.String(), nullable=False),
    sa.ForeignKeyConstraint(['account_id'], ['accounts.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_devices_fingerprint'), 'devices', ['fingerprint'], unique=False)
    op.create_index(op.f('ix_devices_tenant_id'), 'devices', ['tenant_id'], unique=False)
    op.create_table('sharing_cases',
    sa.Column('id', sa.String(), nullable=False),
    sa.Column('account_id', sa.String(), nullable=True),
    sa.Column('status', sa.String(), nullable=True),
    sa.Column('severity', sa.String(), nullable=True),
    sa.Column('evidence', sa.JSON(), nullable=True),
    sa.Column('proposal', sa.JSON(), nullable=True),
    sa.Column('agent_mode', sa.String(), nullable=True),
    sa.Column('agent_note', sa.String(), nullable=True),
    sa.Column('approved_action', sa.String(), nullable=True),
    sa.Column('sent_message', sa.JSON(), nullable=True),
    sa.Column('resolution', sa.String(), nullable=True),
    sa.Column('created_at', sa.DateTime(), nullable=True),
    sa.Column('updated_at', sa.DateTime(), nullable=True),
    sa.Column('tenant_id', sa.String(), nullable=False),
    sa.ForeignKeyConstraint(['account_id'], ['accounts.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_sharing_cases_account_id'), 'sharing_cases', ['account_id'], unique=False)
    op.create_index(op.f('ix_sharing_cases_created_at'), 'sharing_cases', ['created_at'], unique=False)
    op.create_index(op.f('ix_sharing_cases_tenant_id'), 'sharing_cases', ['tenant_id'], unique=False)
    op.create_table('signup_events',
    sa.Column('id', sa.String(), nullable=False),
    sa.Column('account_id', sa.String(), nullable=True),
    sa.Column('email', sa.String(), nullable=True),
    sa.Column('ip_address', sa.String(), nullable=True),
    sa.Column('ip_type', sa.String(), nullable=True),
    sa.Column('fingerprint', sa.String(), nullable=True),
    sa.Column('risk_score', sa.Float(), nullable=True),
    sa.Column('decision', sa.String(), nullable=True),
    sa.Column('reasons', sa.JSON(), nullable=True),
    sa.Column('enforced', sa.Boolean(), nullable=True),
    sa.Column('created_at', sa.DateTime(), nullable=True),
    sa.Column('tenant_id', sa.String(), nullable=False),
    sa.ForeignKeyConstraint(['account_id'], ['accounts.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_signup_events_created_at'), 'signup_events', ['created_at'], unique=False)
    op.create_index(op.f('ix_signup_events_email'), 'signup_events', ['email'], unique=False)
    op.create_index(op.f('ix_signup_events_fingerprint'), 'signup_events', ['fingerprint'], unique=False)
    op.create_index(op.f('ix_signup_events_ip_address'), 'signup_events', ['ip_address'], unique=False)
    op.create_index(op.f('ix_signup_events_tenant_id'), 'signup_events', ['tenant_id'], unique=False)
    op.create_table('login_events',
    sa.Column('id', sa.String(), nullable=False),
    sa.Column('account_id', sa.String(), nullable=True),
    sa.Column('device_id', sa.String(), nullable=True),
    sa.Column('ip_address', sa.String(), nullable=True),
    sa.Column('fingerprint', sa.String(), nullable=True),
    sa.Column('is_known_device', sa.Boolean(), nullable=True),
    sa.Column('otp_required', sa.Boolean(), nullable=True),
    sa.Column('otp_id', sa.String(), nullable=True),
    sa.Column('status', sa.String(), nullable=True),
    sa.Column('created_at', sa.DateTime(), nullable=True),
    sa.Column('tenant_id', sa.String(), nullable=False),
    sa.ForeignKeyConstraint(['account_id'], ['accounts.id'], ),
    sa.ForeignKeyConstraint(['device_id'], ['devices.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_login_events_created_at'), 'login_events', ['created_at'], unique=False)
    op.create_index(op.f('ix_login_events_tenant_id'), 'login_events', ['tenant_id'], unique=False)
    op.create_table('otp_challenges',
    sa.Column('id', sa.String(), nullable=False),
    sa.Column('login_event_id', sa.String(), nullable=True),
    sa.Column('code', sa.String(), nullable=True),
    sa.Column('expires_at', sa.DateTime(), nullable=True),
    sa.Column('verified', sa.Boolean(), nullable=True),
    sa.Column('created_at', sa.DateTime(), nullable=True),
    sa.Column('tenant_id', sa.String(), nullable=False),
    sa.ForeignKeyConstraint(['login_event_id'], ['login_events.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_otp_challenges_tenant_id'), 'otp_challenges', ['tenant_id'], unique=False)

    # Row-level security (Postgres only). Same rule as the app layer, enforced inside the database.
    # NOTE: it only protects when the app connects as a NON-superuser role (see scripts/create_app_role.sql).
    if op.get_bind().dialect.name == "postgresql":
        for t in TENANT_TABLES:
            op.execute(f"ALTER TABLE {t} ENABLE ROW LEVEL SECURITY")
            op.execute(f"ALTER TABLE {t} FORCE ROW LEVEL SECURITY")
            op.execute(
                f"CREATE POLICY tenant_isolation ON {t} "
                f"USING (tenant_id = current_setting('app.tenant_id', true)) "
                f"WITH CHECK (tenant_id = current_setting('app.tenant_id', true))"
            )


def downgrade():
    # ### commands auto generated by Alembic - please adjust! ###
    op.drop_index(op.f('ix_otp_challenges_tenant_id'), table_name='otp_challenges')
    op.drop_table('otp_challenges')
    op.drop_index(op.f('ix_login_events_tenant_id'), table_name='login_events')
    op.drop_index(op.f('ix_login_events_created_at'), table_name='login_events')
    op.drop_table('login_events')
    op.drop_index(op.f('ix_signup_events_tenant_id'), table_name='signup_events')
    op.drop_index(op.f('ix_signup_events_ip_address'), table_name='signup_events')
    op.drop_index(op.f('ix_signup_events_fingerprint'), table_name='signup_events')
    op.drop_index(op.f('ix_signup_events_email'), table_name='signup_events')
    op.drop_index(op.f('ix_signup_events_created_at'), table_name='signup_events')
    op.drop_table('signup_events')
    op.drop_index(op.f('ix_sharing_cases_tenant_id'), table_name='sharing_cases')
    op.drop_index(op.f('ix_sharing_cases_created_at'), table_name='sharing_cases')
    op.drop_index(op.f('ix_sharing_cases_account_id'), table_name='sharing_cases')
    op.drop_table('sharing_cases')
    op.drop_index(op.f('ix_devices_tenant_id'), table_name='devices')
    op.drop_index(op.f('ix_devices_fingerprint'), table_name='devices')
    op.drop_table('devices')
    op.drop_index(op.f('ix_api_keys_tenant_id'), table_name='api_keys')
    op.drop_index(op.f('ix_api_keys_key_hash'), table_name='api_keys')
    op.drop_table('api_keys')
    op.drop_index(op.f('ix_trial_subscriptions_tenant_id'), table_name='trial_subscriptions')
    op.drop_index(op.f('ix_trial_subscriptions_paypal_subscription_id'), table_name='trial_subscriptions')
    op.drop_index(op.f('ix_trial_subscriptions_paypal_payer_id'), table_name='trial_subscriptions')
    op.drop_index(op.f('ix_trial_subscriptions_email'), table_name='trial_subscriptions')
    op.drop_index(op.f('ix_trial_subscriptions_created_at'), table_name='trial_subscriptions')
    op.drop_table('trial_subscriptions')
    op.drop_table('tenants')
    op.drop_index(op.f('ix_outcomes_tenant_id'), table_name='outcomes')
    op.drop_index(op.f('ix_outcomes_signup_event_id'), table_name='outcomes')
    op.drop_table('outcomes')
    op.drop_index(op.f('ix_audit_log_tenant_id'), table_name='audit_log')
    op.drop_index(op.f('ix_audit_log_created_at'), table_name='audit_log')
    op.drop_index(op.f('ix_audit_log_action'), table_name='audit_log')
    op.drop_table('audit_log')
    op.drop_table('app_settings')
    op.drop_index(op.f('ix_accounts_tenant_id'), table_name='accounts')
    op.drop_index(op.f('ix_accounts_email'), table_name='accounts')
    op.drop_table('accounts')
