from collections.abc import Iterator

from fastapi import APIRouter, Depends, HTTPException, Response, status as http_status

from app.db.schema import SessionLocal
from app.models.produto import (
    ProdutoCreate,
    ProdutoResponse,
    ProdutoUpdate,
    StatusProduto,
)
from app.services.produto_service import (
    IngredienteInexistente,
    ProdutoNaoEncontrado,
    ProdutoService,
)

router = APIRouter()


def get_produto_service() -> Iterator[ProdutoService]:
    session = SessionLocal()
    try:
        yield ProdutoService(session=session)
    finally:
        session.close()


def _ingrediente_inexistente_http(exc: IngredienteInexistente) -> HTTPException:
    return HTTPException(
        status_code=http_status.HTTP_422_UNPROCESSABLE_CONTENT,
        detail=str(exc),
    )


@router.get(
    "/produtos",
    response_model=list[ProdutoResponse],
    summary="Listar produtos",
    description=(
        "Lista os produtos do cardápio. Filtros opcionais: `nome` (busca por "
        "trecho, sem diferenciar maiúsculas de minúsculas), `categoria` "
        "(correspondência exata) e `status`."
    ),
)
def listar_produtos(
    nome: str | None = None,
    categoria: str | None = None,
    status: StatusProduto | None = None,
    service: ProdutoService = Depends(get_produto_service),
):
    return service.listar(nome=nome, categoria=categoria, status=status)


@router.post(
    "/produtos",
    response_model=ProdutoResponse,
    status_code=http_status.HTTP_201_CREATED,
    summary="Criar produto",
    description=(
        "Cadastra um produto com sua receita. A receita deve conter pelo menos "
        "um ingrediente existente."
    ),
    responses={
        422: {"description": "Dados inválidos ou ingrediente inexistente"},
    },
)
def criar_produto(
    produto: ProdutoCreate,
    service: ProdutoService = Depends(get_produto_service),
):
    try:
        return service.criar(produto)
    except IngredienteInexistente as exc:
        raise _ingrediente_inexistente_http(exc) from None


@router.get(
    "/produtos/{produto_id}",
    response_model=ProdutoResponse,
    summary="Buscar produto",
    description="Retorna os dados completos de um produto, incluindo sua receita.",
    responses={404: {"description": "Produto não encontrado"}},
)
def buscar_produto(
    produto_id: int,
    service: ProdutoService = Depends(get_produto_service),
):
    produto = service.buscar(produto_id)
    if produto is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail="Produto não encontrado",
        )
    return produto


@router.put(
    "/produtos/{produto_id}",
    response_model=ProdutoResponse,
    summary="Atualizar produto",
    description=(
        "Altera os dados de um produto, substituindo integralmente sua receita."
    ),
    responses={
        404: {"description": "Produto não encontrado"},
        422: {"description": "Dados inválidos ou ingrediente inexistente"},
    },
)
def atualizar_produto(
    produto_id: int,
    produto: ProdutoUpdate,
    service: ProdutoService = Depends(get_produto_service),
):
    try:
        return service.atualizar(produto_id, produto)
    except ProdutoNaoEncontrado:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail="Produto não encontrado",
        ) from None
    except IngredienteInexistente as exc:
        raise _ingrediente_inexistente_http(exc) from None


@router.delete(
    "/produtos/{produto_id}",
    status_code=http_status.HTTP_204_NO_CONTENT,
    summary="Excluir produto",
    description="Remove um produto e sua receita. Não retorna conteúdo.",
    responses={404: {"description": "Produto não encontrado"}},
)
def excluir_produto(
    produto_id: int,
    service: ProdutoService = Depends(get_produto_service),
) -> Response:
    try:
        service.excluir(produto_id)
    except ProdutoNaoEncontrado:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail="Produto não encontrado",
        ) from None
    return Response(status_code=http_status.HTTP_204_NO_CONTENT)
