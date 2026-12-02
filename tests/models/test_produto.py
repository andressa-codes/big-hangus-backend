from decimal import Decimal
from typing import Any

import pytest
from pydantic import ValidationError

from app.models.ingrediente import UnidadeMedida
from app.models.produto import ProdutoCreate, ProdutoResponse, StatusProduto


def produto_data(**overrides: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "nome": "X-Burger",
        "descricao": "Hambúrguer com queijo e presunto",
        "preco": Decimal("25.90"),
        "categoria": "Lanches",
        "status": "ativo",
        "itens_receita": [
            {"ingrediente_id": 1, "quantidade": Decimal("0.150")},
            {"ingrediente_id": 2, "quantidade": Decimal("1")},
        ],
    }
    data.update(overrides)
    return data


def test_cria_produto_valido() -> None:
    produto = ProdutoCreate(**produto_data())

    assert produto.nome == "X-Burger"
    assert produto.status is StatusProduto.ATIVO
    assert len(produto.itens_receita) == 2


def test_status_padrao_e_ativo() -> None:
    data = produto_data()
    data.pop("status")

    produto = ProdutoCreate(**data)

    assert produto.status is StatusProduto.ATIVO


def test_descricao_e_opcional() -> None:
    data = produto_data()
    data.pop("descricao")

    produto = ProdutoCreate(**data)

    assert produto.descricao is None


def test_rejeita_receita_vazia() -> None:
    with pytest.raises(ValidationError):
        ProdutoCreate(**produto_data(itens_receita=[]))


@pytest.mark.parametrize("quantidade", ["0", "-1"])
def test_rejeita_quantidade_nao_positiva(quantidade: str) -> None:
    with pytest.raises(ValidationError):
        ProdutoCreate(
            **produto_data(
                itens_receita=[
                    {"ingrediente_id": 1, "quantidade": quantidade},
                ]
            )
        )


def test_rejeita_ingrediente_duplicado_na_receita() -> None:
    with pytest.raises(ValidationError):
        ProdutoCreate(
            **produto_data(
                itens_receita=[
                    {"ingrediente_id": 1, "quantidade": "0.150"},
                    {"ingrediente_id": 1, "quantidade": "0.200"},
                ]
            )
        )


def test_rejeita_status_invalido() -> None:
    with pytest.raises(ValidationError):
        ProdutoCreate(**produto_data(status="pausado"))


def test_rejeita_preco_negativo() -> None:
    with pytest.raises(ValidationError):
        ProdutoCreate(**produto_data(preco=Decimal("-1")))


def test_serializa_receita_enriquecida() -> None:
    produto = ProdutoResponse(
        id=1,
        **produto_data(
            itens_receita=[
                {
                    "ingrediente": {
                        "id": 1,
                        "nome": "Queijo mussarela",
                        "unidade_medida": "kg",
                    },
                    "quantidade": "0.150",
                }
            ]
        ),
    )

    item = produto.itens_receita[0]
    assert item.ingrediente.nome == "Queijo mussarela"
    assert item.ingrediente.unidade_medida is UnidadeMedida.KG
    assert produto.model_dump()["itens_receita"][0]["ingrediente"]["nome"] == (
        "Queijo mussarela"
    )
