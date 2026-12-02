from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.ingrediente import UnidadeMedida


class StatusProduto(str, Enum):
    ATIVO = "ativo"
    INATIVO = "inativo"


# exemplo exibido na documentação (/docs)
EXEMPLO_PRODUTO = {
    "nome": "X-Burger",
    "descricao": "Hambúrguer com queijo e presunto",
    "preco": 25.90,
    "categoria": "Lanches",
    "status": "ativo",
    "itens_receita": [
        {"ingrediente_id": 1, "quantidade": 0.150},
        {"ingrediente_id": 2, "quantidade": 1},
    ],
}

EXEMPLO_PRODUTO_RESPOSTA = {
    "id": 1,
    **EXEMPLO_PRODUTO,
    "itens_receita": [
        {
            "ingrediente": {
                "id": 1,
                "nome": "Queijo mussarela",
                "unidade_medida": "kg",
            },
            "quantidade": 0.150,
        },
        {
            "ingrediente": {
                "id": 2,
                "nome": "Pão de hambúrguer",
                "unidade_medida": "kg",
            },
            "quantidade": 1,
        },
    ],
}


class IngredienteResumo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nome: str
    unidade_medida: UnidadeMedida


class ItemReceitaCreate(BaseModel):
    ingrediente_id: int
    quantidade: Decimal = Field(gt=0, max_digits=10, decimal_places=3)


class ItemReceitaResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    ingrediente: IngredienteResumo
    quantidade: Decimal = Field(gt=0, max_digits=10, decimal_places=3)


class ProdutoBase(BaseModel):
    nome: str = Field(min_length=1, max_length=100)
    descricao: str | None = Field(default=None, max_length=255)
    preco: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    categoria: str = Field(min_length=1, max_length=50)
    status: StatusProduto = StatusProduto.ATIVO


class ProdutoCreate(ProdutoBase):
    itens_receita: list[ItemReceitaCreate] = Field(min_length=1)

    model_config = ConfigDict(json_schema_extra={"examples": [EXEMPLO_PRODUTO]})

    @model_validator(mode="after")
    def validar_ingredientes_unicos(self) -> "ProdutoCreate":
        ingredientes = [item.ingrediente_id for item in self.itens_receita]
        if len(ingredientes) != len(set(ingredientes)):
            raise ValueError("A receita não pode conter ingredientes duplicados")
        return self


class ProdutoUpdate(ProdutoCreate):
    pass


class ProdutoResponse(ProdutoBase):
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={"examples": [EXEMPLO_PRODUTO_RESPOSTA]},
    )

    id: int
    itens_receita: list[ItemReceitaResponse]
