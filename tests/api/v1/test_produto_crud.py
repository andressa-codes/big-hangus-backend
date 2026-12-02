from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api.v1.produto import get_produto_service
from app.db.schema import Ingrediente, ItemReceita, Produto
from app.main import app
from app.services.produto_service import ProdutoService
from tests.test_db import TestingSessionLocal

client = TestClient(app)


def override_get_produto_service():
    session = TestingSessionLocal()
    try:
        yield ProdutoService(session=session)
    finally:
        session.close()


app.dependency_overrides[get_produto_service] = override_get_produto_service


@pytest.fixture(autouse=True)
def limpar_produtos():
    session = TestingSessionLocal()
    session.query(ItemReceita).delete()
    session.query(Produto).delete()
    session.query(Ingrediente).delete()
    session.commit()
    session.close()
    yield


def criar_ingrediente(
    nome: str = "Queijo mussarela",
    unidade_medida: str = "kg",
) -> int:
    session = TestingSessionLocal()
    ingrediente = Ingrediente(
        nome=nome,
        preco=Decimal("10.00"),
        quantidade_disponivel=Decimal("10.000"),
        unidade_medida=unidade_medida,
        quantidade_minima=Decimal("1.000"),
    )
    session.add(ingrediente)
    session.commit()
    session.refresh(ingrediente)
    ingrediente_id = ingrediente.id
    session.close()
    return ingrediente_id


def dados_produto(
    ingrediente_ids: list[int],
    **sobrescritas: Any,
) -> dict[str, Any]:
    dados: dict[str, Any] = {
        "nome": "X-Burger",
        "descricao": "Hambúrguer com queijo e presunto",
        "preco": "25.90",
        "categoria": "Lanches",
        "status": "ativo",
        "itens_receita": [
            {"ingrediente_id": ingrediente_id, "quantidade": "0.150"}
            for ingrediente_id in ingrediente_ids
        ],
    }
    dados.update(sobrescritas)
    return dados


def criar_produto(
    ingrediente_ids: list[int],
    **sobrescritas: Any,
) -> dict[str, Any]:
    resposta = client.post(
        "/api/v1/produtos",
        json=dados_produto(ingrediente_ids, **sobrescritas),
    )
    assert resposta.status_code == 201
    return resposta.json()


def test_cria_produto_com_receita() -> None:
    queijo = criar_ingrediente("Queijo mussarela")
    pao = criar_ingrediente("Pão de hambúrguer")

    resposta = client.post(
        "/api/v1/produtos",
        json=dados_produto([queijo, pao]),
    )

    assert resposta.status_code == 201
    produto = resposta.json()
    assert produto["nome"] == "X-Burger"
    assert produto["status"] == "ativo"
    itens = {
        item["ingrediente"]["id"]: item for item in produto["itens_receita"]
    }
    assert set(itens) == {queijo, pao}
    assert itens[queijo]["ingrediente"]["nome"] == "Queijo mussarela"
    assert itens[queijo]["ingrediente"]["unidade_medida"] == "kg"


def test_cria_produto_com_ingrediente_inexistente() -> None:
    resposta = client.post(
        "/api/v1/produtos",
        json=dados_produto([999]),
    )

    assert resposta.status_code == 422
    assert "999" in resposta.json()["detail"]


def test_cria_produto_com_receita_vazia() -> None:
    resposta = client.post(
        "/api/v1/produtos",
        json=dados_produto([], itens_receita=[]),
    )

    assert resposta.status_code == 422


@pytest.mark.parametrize("quantidade", ["0", "-1"])
def test_cria_produto_com_quantidade_nao_positiva(quantidade: str) -> None:
    ingrediente_id = criar_ingrediente()

    resposta = client.post(
        "/api/v1/produtos",
        json=dados_produto(
            [ingrediente_id],
            itens_receita=[
                {"ingrediente_id": ingrediente_id, "quantidade": quantidade}
            ],
        ),
    )

    assert resposta.status_code == 422


def test_cria_produto_com_ingrediente_duplicado() -> None:
    ingrediente_id = criar_ingrediente()

    resposta = client.post(
        "/api/v1/produtos",
        json=dados_produto([ingrediente_id, ingrediente_id]),
    )

    assert resposta.status_code == 422


@pytest.mark.parametrize(
    ("campo", "valor"),
    [("preco", "-1"), ("status", "pausado")],
)
def test_cria_produto_com_dados_invalidos(campo: str, valor: str) -> None:
    ingrediente_id = criar_ingrediente()

    resposta = client.post(
        "/api/v1/produtos",
        json=dados_produto([ingrediente_id], **{campo: valor}),
    )

    assert resposta.status_code == 422


def test_lista_produtos_vazia() -> None:
    resposta = client.get("/api/v1/produtos")

    assert resposta.status_code == 200
    assert resposta.json() == []


def test_lista_produtos_com_receita() -> None:
    ingrediente_id = criar_ingrediente()
    criar_produto([ingrediente_id], nome="X-Burger")
    criar_produto(
        [ingrediente_id],
        nome="Suco de laranja",
        categoria="Bebidas",
        status="inativo",
    )

    resposta = client.get("/api/v1/produtos")

    assert resposta.status_code == 200
    produtos = resposta.json()
    assert [produto["nome"] for produto in produtos] == [
        "X-Burger",
        "Suco de laranja",
    ]
    assert produtos[0]["itens_receita"][0]["ingrediente"]["id"] == ingrediente_id


def test_filtra_produtos_por_nome() -> None:
    ingrediente_id = criar_ingrediente()
    criar_produto([ingrediente_id], nome="X-Burger")
    criar_produto([ingrediente_id], nome="Suco de laranja")

    resposta = client.get("/api/v1/produtos", params={"nome": "BURGER"})

    assert resposta.status_code == 200
    assert [produto["nome"] for produto in resposta.json()] == ["X-Burger"]


def test_filtra_produtos_por_categoria() -> None:
    ingrediente_id = criar_ingrediente()
    criar_produto([ingrediente_id], nome="X-Burger", categoria="Lanches")
    criar_produto([ingrediente_id], nome="Suco de laranja", categoria="Bebidas")

    resposta = client.get("/api/v1/produtos", params={"categoria": "Bebidas"})

    assert resposta.status_code == 200
    assert [produto["nome"] for produto in resposta.json()] == ["Suco de laranja"]


def test_filtra_produtos_por_status() -> None:
    ingrediente_id = criar_ingrediente()
    criar_produto([ingrediente_id], nome="X-Burger", status="ativo")
    criar_produto([ingrediente_id], nome="Suco de laranja", status="inativo")

    resposta = client.get("/api/v1/produtos", params={"status": "inativo"})

    assert resposta.status_code == 200
    assert [produto["nome"] for produto in resposta.json()] == ["Suco de laranja"]


def test_busca_produto_por_id() -> None:
    ingrediente_id = criar_ingrediente()
    criado = criar_produto([ingrediente_id])

    resposta = client.get(f"/api/v1/produtos/{criado['id']}")

    assert resposta.status_code == 200
    produto = resposta.json()
    assert produto["id"] == criado["id"]
    assert produto["itens_receita"][0]["ingrediente"]["id"] == ingrediente_id


def test_busca_produto_inexistente() -> None:
    resposta = client.get("/api/v1/produtos/999")

    assert resposta.status_code == 404
    assert resposta.json()["detail"] == "Produto não encontrado"


def test_atualiza_produto_substituindo_receita() -> None:
    queijo = criar_ingrediente("Queijo mussarela")
    presunto = criar_ingrediente("Presunto")
    pao = criar_ingrediente("Pão de hambúrguer")
    criado = criar_produto([queijo, presunto])

    resposta = client.put(
        f"/api/v1/produtos/{criado['id']}",
        json=dados_produto(
            [pao],
            nome="X-Salada",
            descricao="Hambúrguer com salada",
            preco="27.50",
        ),
    )

    assert resposta.status_code == 200
    produto = resposta.json()
    assert produto["nome"] == "X-Salada"
    assert produto["descricao"] == "Hambúrguer com salada"
    assert [item["ingrediente"]["id"] for item in produto["itens_receita"]] == [pao]


def test_atualiza_produto_inexistente() -> None:
    ingrediente_id = criar_ingrediente()

    resposta = client.put(
        "/api/v1/produtos/999",
        json=dados_produto([ingrediente_id]),
    )

    assert resposta.status_code == 404
    assert resposta.json()["detail"] == "Produto não encontrado"


def test_atualiza_produto_com_ingrediente_inexistente() -> None:
    ingrediente_id = criar_ingrediente()
    criado = criar_produto([ingrediente_id])

    resposta = client.put(
        f"/api/v1/produtos/{criado['id']}",
        json=dados_produto([999]),
    )

    assert resposta.status_code == 422
    assert "999" in resposta.json()["detail"]


def test_atualiza_produto_com_dados_invalidos() -> None:
    ingrediente_id = criar_ingrediente()
    criado = criar_produto([ingrediente_id])

    resposta = client.put(
        f"/api/v1/produtos/{criado['id']}",
        json=dados_produto(
            [ingrediente_id],
            itens_receita=[
                {"ingrediente_id": ingrediente_id, "quantidade": "0"}
            ],
        ),
    )

    assert resposta.status_code == 422


def test_exclui_produto_em_cascata() -> None:
    ingrediente_id = criar_ingrediente()
    criado = criar_produto([ingrediente_id])

    resposta = client.delete(f"/api/v1/produtos/{criado['id']}")

    assert resposta.status_code == 204
    assert client.get(f"/api/v1/produtos/{criado['id']}").status_code == 404
    assert client.get("/api/v1/produtos").json() == []

    session = TestingSessionLocal()
    try:
        assert session.query(ItemReceita).count() == 0
    finally:
        session.close()


def test_exclui_produto_inexistente() -> None:
    resposta = client.delete("/api/v1/produtos/999")

    assert resposta.status_code == 404
    assert resposta.json()["detail"] == "Produto não encontrado"
