"""
Schemas Pydantic v2 para Cachorro.
"""
from pydantic import BaseModel, Field, ConfigDict, field_validator
from app.schemas.tratamento import formatar_nome, formatar_texto_livre
from typing import Optional, List, Literal
from datetime import datetime

EXAMPLE_RACA = "Golden Retriever"


class _TratamentoCachorro:
    """Padroniza os dados digitados (ver schemas/tratamento.py)."""

    @field_validator("nome", mode="before", check_fields=False)
    @classmethod
    def _tratar_nome(cls, v):
        return formatar_nome(v, obrigatorio=True) if v is not None else v

    @field_validator("raca", mode="before", check_fields=False)
    @classmethod
    def _tratar_raca(cls, v):
        return formatar_nome(v, obrigatorio=False)

    @field_validator("observacoes", mode="before", check_fields=False)
    @classmethod
    def _tratar_obs(cls, v):
        return formatar_texto_livre(v)


class CachorroBase(BaseModel):
    """Schema base para cachorro"""
    nome: str = Field(..., min_length=1, max_length=100, description="Nome do pet")
    raca: Optional[str] = Field(None, max_length=50, description="Raça do cachorro")
    porte: Literal["pequeno", "medio", "grande"] = Field(
        default="medio",
        description="Porte do cachorro: pequeno, medio ou grande"
    )
    observacoes: Optional[str] = Field(None, description="Observações gerais sobre o pet")
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "nome": "Rex",
                "raca": EXAMPLE_RACA,
                "porte": "grande",
                "observacoes": "Alergia a determinados shampoos"
            }
        }
    )


class CachorroCreate(_TratamentoCachorro, CachorroBase):
    """Schema para criar cachorro (requer cliente_id)"""
    cliente_id: int = Field(..., gt=0, description="ID do dono do cachorro")
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "cliente_id": 1,
                "nome": "Rex",
                "raca": EXAMPLE_RACA,
                "porte": "grande",
                "observacoes": "Muito tranquilo durante o banho"
            }
        }
    )


class CachorroUpdate(_TratamentoCachorro, BaseModel):
    """Schema para atualização parcial"""
    nome: Optional[str] = Field(None, min_length=1, max_length=100)
    raca: Optional[str] = Field(None, max_length=50)
    porte: Optional[Literal["pequeno", "medio", "grande"]] = None
    observacoes: Optional[str] = None
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "observacoes": "Atualizado: desenvolveu alergia recentemente"
            }
        }
    )


class CachorroResponse(CachorroBase):
    """Schema de resposta completo"""
    id: int
    cliente_id: int
    criado_em: datetime

    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "id": 1,
                "cliente_id": 1,
                "nome": "Rex",
                "raca": EXAMPLE_RACA,
                "porte": "grande",
                "observacoes": "Alergia a shampoos com perfume",
                "criado_em": "2024-01-15T10:30:00"
            }
        }
    )


# Schema para pacote aninhado
class _PacoteSimples(BaseModel):
    """Pacote simplificado para listagem"""
    id: int
    tipo_plano: str
    valor_cobrado: float
    ativo: bool
    status_pagamento: str
    
    model_config = ConfigDict(from_attributes=True)


class CachorroWithPacotes(CachorroResponse):
    """Schema incluindo histórico de pacotes"""
    pacotes: List[_PacoteSimples] = []

    model_config = ConfigDict(from_attributes=True)