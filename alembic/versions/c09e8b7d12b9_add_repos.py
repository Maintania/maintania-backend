"""add repos

Revision ID: c09e8b7d12b9
Revises: 163d482059e7
Create Date: 2026-02-16 23:28:07.663007

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c09e8b7d12b9'
down_revision: Union[str, Sequence[str], None] = '163d482059e7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade():
    with op.batch_alter_table('fix_knowledge') as batch_op:
        batch_op.add_column(sa.Column('repo_id', sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            'fk_fix_knowledge_repo_id',
            'repos',
            ['repo_id'],
            ['id']
        )

def downgrade():
    with op.batch_alter_table('fix_knowledge') as batch_op:
        batch_op.drop_constraint('fk_fix_knowledge_repo_id', type_='foreignkey')
        batch_op.drop_column('repo_id')
