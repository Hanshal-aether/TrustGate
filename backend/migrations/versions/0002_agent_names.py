"""agent first names by country

Revision ID: 0002
Revises: 0001
"""
from alembic import op
import sqlalchemy as sa

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('accounts', sa.Column('country', sa.String(), nullable=True))
    op.add_column('accounts', sa.Column('lang', sa.String(), nullable=True))
    op.add_column('sharing_cases', sa.Column('agent_name', sa.String(), nullable=True))


def downgrade():
    op.drop_column('sharing_cases', 'agent_name')
    op.drop_column('accounts', 'lang')
    op.drop_column('accounts', 'country')
