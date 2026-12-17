"""Add Token-2022 support fields to mints table

Revision ID: 006_add_token_2022_to_mints
Revises: 005_initial_spam_addresses_table
Create Date: 2026-05-08 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '006_add_token_2022_to_mints'
down_revision = '005_initial_spam_addresses_table'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Add Token-2022 support columns to mints table
    op.add_column('mints', sa.Column('token_standard', sa.String(), nullable=False, server_default='Token'))
    op.add_column('mints', sa.Column('token_2022_metadata', sa.JSON(), nullable=True))
    op.add_column('mints', sa.Column('token_2022_metadata_pointer', sa.JSON(), nullable=True))
    op.add_column('mints', sa.Column('token_2022_extensions', sa.JSON(), nullable=True))


def downgrade() -> None:
    # Remove Token-2022 support columns from mints table
    op.drop_column('mints', 'token_2022_extensions')
    op.drop_column('mints', 'token_2022_metadata_pointer')
    op.drop_column('mints', 'token_2022_metadata')
    op.drop_column('mints', 'token_standard')
