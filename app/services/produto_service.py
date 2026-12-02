from sqlalchemy.orm import Query, Session, selectinload

from app.db.schema import Ingrediente, ItemReceita, Produto
from app.models.produto import (
    ItemReceitaCreate,
    ProdutoCreate,
    ProdutoUpdate,
    StatusProduto,
)


class ProdutoNaoEncontrado(Exception):
    pass


class IngredienteInexistente(Exception):
    def __init__(self, ingrediente_ids: list[int]):
        self.ingrediente_ids = ingrediente_ids
        ids = ", ".join(str(ingrediente_id) for ingrediente_id in ingrediente_ids)
        super().__init__(f"Ingrediente(s) não encontrado(s): {ids}")


class ProdutoService:
    def __init__(self, session: Session):
        self._db = session

    def listar(
        self,
        nome: str | None = None,
        categoria: str | None = None,
        status: StatusProduto | None = None,
    ) -> list[Produto]:
        query = self._query_com_receita()
        if nome:
            query = query.filter(Produto.nome.ilike(f"%{nome}%"))
        if categoria:
            query = query.filter(Produto.categoria == categoria)
        if status is not None:
            query = query.filter(Produto.status == status.value)
        return query.order_by(Produto.id).all()

    def buscar(self, produto_id: int) -> Produto | None:
        return (
            self._query_com_receita()
            .filter(Produto.id == produto_id)
            .first()
        )

    def criar(self, dados: ProdutoCreate) -> Produto:
        self._validar_ingredientes(dados.itens_receita)
        produto = Produto(
            **self._dados_do_produto(dados),
            itens_receita=[
                ItemReceita(
                    ingrediente_id=item.ingrediente_id,
                    quantidade=item.quantidade,
                )
                for item in dados.itens_receita
            ],
        )
        self._db.add(produto)
        self._db.commit()
        return self._buscar_ou_falhar(produto.id)

    def atualizar(self, produto_id: int, dados: ProdutoUpdate) -> Produto:
        produto = self.buscar(produto_id)
        if produto is None:
            raise ProdutoNaoEncontrado

        self._validar_ingredientes(dados.itens_receita)
        for campo, valor in self._dados_do_produto(dados).items():
            setattr(produto, campo, valor)
        self._substituir_receita(produto, dados.itens_receita)

        self._db.commit()
        return self._buscar_ou_falhar(produto_id)

    def excluir(self, produto_id: int) -> None:
        produto = self.buscar(produto_id)
        if produto is None:
            raise ProdutoNaoEncontrado

        self._db.delete(produto)
        self._db.commit()

    def _query_com_receita(self) -> Query[Produto]:
        return self._db.query(Produto).options(
            selectinload(Produto.itens_receita).joinedload(ItemReceita.ingrediente)
        )

    def _buscar_ou_falhar(self, produto_id: int) -> Produto:
        produto = self.buscar(produto_id)
        if produto is None:
            raise ProdutoNaoEncontrado
        return produto

    def _validar_ingredientes(self, itens: list[ItemReceitaCreate]) -> None:
        ingrediente_ids = {item.ingrediente_id for item in itens}
        encontrados = {
            row[0]
            for row in self._db.query(Ingrediente.id)
            .filter(Ingrediente.id.in_(ingrediente_ids))
            .all()
        }
        faltantes = sorted(ingrediente_ids - encontrados)
        if faltantes:
            raise IngredienteInexistente(faltantes)

    def _dados_do_produto(
        self,
        dados: ProdutoCreate | ProdutoUpdate,
    ) -> dict[str, object]:
        valores = dados.model_dump(exclude={"itens_receita"})
        valores["status"] = dados.status.value
        return valores

    def _substituir_receita(
        self,
        produto: Produto,
        itens: list[ItemReceitaCreate],
    ) -> None:
        produto.itens_receita.clear()
        self._db.flush()
        produto.itens_receita.extend(
            ItemReceita(
                ingrediente_id=item.ingrediente_id,
                quantidade=item.quantidade,
            )
            for item in itens
        )
