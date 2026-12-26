"""admin role, account status, manual order status, dish image, hashed MCP tokens"""
from alembic import op
import sqlalchemy as sa

revision = '0003'
down_revision = '0002'


def upgrade() -> None:
    op.add_column('users', sa.Column('role', sa.String(length=10), nullable=False, server_default='customer'))
    op.add_column('users', sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.true()))
    op.create_index(op.f('ix_users_role'), 'users', ['role'], unique=False)
    op.add_column('orders', sa.Column('manual_status', sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column('dishes', sa.Column('image_url', sa.String(length=300), nullable=True))
    op.add_column('mcp_tokens', sa.Column('token_hash', sa.String(length=64), nullable=True))
    op.add_column('mcp_tokens', sa.Column('use_count', sa.Integer(), nullable=False, server_default='0'))
    op.add_column('mcp_tokens', sa.Column('created_by', sa.String(length=36), nullable=True))


def downgrade() -> None:
    op.drop_column('mcp_tokens', 'created_by')
    op.drop_column('mcp_tokens', 'use_count')
    op.drop_column('mcp_tokens', 'token_hash')
    op.drop_column('dishes', 'image_url')
    op.drop_column('orders', 'manual_status')
    op.drop_index(op.f('ix_users_role'), table_name='users')
    op.drop_column('users', 'is_active')
    op.drop_column('users', 'role')
