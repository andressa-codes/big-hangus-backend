"""create produtos e itens_receita

Revision ID: 3bb72ded0936
Revises: b84db7f83fd0
Create Date: 2026-12-02 08:54:27.096947

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '3bb72ded0936'
down_revision: Union[str, Sequence[str], None] = 'b84db7f83fd0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "produtos",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("nome", sa.String(length=100), nullable=False),
        sa.Column("descricao", sa.String(length=255), nullable=True),
        sa.Column("preco", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("categoria", sa.String(length=50), nullable=False),
        sa.Column("status", sa.String(length=10), nullable=False),
        sa.CheckConstraint("preco >= 0", name="preco"),
        sa.CheckConstraint(
            "status IN ('ativo', 'inativo')",
            name="status",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_produtos")),
    )
    op.create_table(
        "itens_receita",
        sa.Column("produto_id", sa.Integer(), nullable=False),
        sa.Column("ingrediente_id", sa.Integer(), nullable=False),
        sa.Column("quantidade", sa.Numeric(precision=10, scale=3), nullable=False),
        sa.CheckConstraint("quantidade > 0", name="quantidade"),
        sa.ForeignKeyConstraint(
            ["produto_id"],
            ["produtos.id"],
            name=op.f("fk_itens_receita_produto_id_produtos"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["ingrediente_id"],
            ["ingredientes.id"],
            name=op.f("fk_itens_receita_ingrediente_id_ingredientes"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint(
            "produto_id",
            "ingrediente_id",
            name=op.f("pk_itens_receita"),
        ),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("itens_receita")
    op.drop_table("produtos")
