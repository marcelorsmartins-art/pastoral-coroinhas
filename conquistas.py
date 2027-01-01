# -*- coding: utf-8 -*-
"""Medalhas e conquistas (gamificação) da Pastoral dos Coroinhas.

Módulo sem dependências de Streamlit, banco ou ReportLab para ser usado tanto
pelo backend SQLite (``database.py``) quanto pelo Supabase
(``supabase_backend.py``), pelos testes e pela interface.
"""

from __future__ import annotations

from typing import Any

MEDALHAS: tuple[dict[str, str], ...] = (
    {
        "id": "dez_missas",
        "icone": "🏅",
        "nome": "10 Missas Servidas",
        "descricao": "Conquistada ao servir em pelo menos 10 missas.",
    },
    {
        "id": "vinte_cinco_missas",
        "icone": "🏆",
        "nome": "25 Missas Servidas",
        "descricao": "Conquistada ao servir em pelo menos 25 missas.",
    },
    {
        "id": "anjo_da_guarda",
        "icone": "🔥",
        "nome": "Anjo da Guarda",
        "descricao": "Conquistada ao fazer pelo menos 3 substituições.",
    },
    {
        "id": "cem_por_cento",
        "icone": "⭐",
        "nome": "100% Assíduo",
        "descricao": "Conquistada com pelo menos 3 participações e nenhuma falta.",
    },
    {
        "id": "coroinha_aplicado",
        "icone": "📚",
        "nome": "Coroinha Aplicado",
        "descricao": "Conquistada ao participar de pelo menos 3 reuniões ou ensaios.",
    },
)

MEDALHAS_POR_ID: dict[str, dict[str, str]] = {
    medalha["id"]: medalha for medalha in MEDALHAS
}


def _inteiro_nao_negativo(valor: Any) -> int:
    try:
        return max(0, int(valor or 0))
    except (TypeError, ValueError):
        return 0


def calcular_medalhas(
    serviu: Any,
    substituicoes: Any,
    faltas: Any,
    total_registros: Any = None,
    reunioes_presentes: Any = 0,
) -> list[dict[str, str]]:
    """Devolve as medalhas conquistadas por um coroinha.

    Critérios:
    - ``10 Missas Servidas``: ``serviu >= 10``;
    - ``25 Missas Servidas``: ``serviu >= 25``;
    - ``Anjo da Guarda``: ``substituicoes >= 3``;
    - ``100% Assíduo``: ``total_registros >= 3`` e ``faltas == 0``;
    - ``Coroinha Aplicado``: ``reunioes_presentes >= 3``.

    As medalhas são cumulativas (quem serviu 25 vezes também recebe a de 10).
    Retorna uma lista de cópias dos dicionários de ``MEDALHAS``.
    """
    total_serviu = _inteiro_nao_negativo(serviu)
    total_substituicoes = _inteiro_nao_negativo(substituicoes)
    total_faltas = _inteiro_nao_negativo(faltas)
    total_reunioes = _inteiro_nao_negativo(reunioes_presentes)
    if total_registros is None:
        total_participacoes = total_serviu + total_faltas
    else:
        total_participacoes = _inteiro_nao_negativo(total_registros)

    conquistadas: list[dict[str, str]] = []
    if total_serviu >= 10:
        conquistadas.append(dict(MEDALHAS_POR_ID["dez_missas"]))
    if total_serviu >= 25:
        conquistadas.append(dict(MEDALHAS_POR_ID["vinte_cinco_missas"]))
    if total_substituicoes >= 3:
        conquistadas.append(dict(MEDALHAS_POR_ID["anjo_da_guarda"]))
    if total_participacoes >= 3 and total_faltas == 0:
        conquistadas.append(dict(MEDALHAS_POR_ID["cem_por_cento"]))
    if total_reunioes >= 3:
        conquistadas.append(dict(MEDALHAS_POR_ID["coroinha_aplicado"]))
    return conquistadas


def progresso_medalhas(
    serviu: Any,
    substituicoes: Any,
    faltas: Any,
    total_registros: Any = None,
    reunioes_presentes: Any = 0,
) -> list[dict[str, Any]]:
    """Lista o progresso das medalhas ainda não conquistadas e alcançáveis.

    Cada item traz ``id``, ``icone``, ``nome``, ``descricao``, ``atual``,
    ``alvo``, ``restante`` e ``percentual`` (0 a 100), ordenado do maior
    percentual para o menor. A medalha ``100% Assíduo`` deixa de ser listada
    quando já existe alguma falta, pois nesse critério ela não é mais
    alcançável.
    """
    total_serviu = _inteiro_nao_negativo(serviu)
    total_substituicoes = _inteiro_nao_negativo(substituicoes)
    total_faltas = _inteiro_nao_negativo(faltas)
    total_reunioes = _inteiro_nao_negativo(reunioes_presentes)
    if total_registros is None:
        total_participacoes = total_serviu + total_faltas
    else:
        total_participacoes = _inteiro_nao_negativo(total_registros)

    metas: list[tuple[str, int, int]] = [
        ("dez_missas", total_serviu, 10),
        ("vinte_cinco_missas", total_serviu, 25),
        ("anjo_da_guarda", total_substituicoes, 3),
        ("coroinha_aplicado", total_reunioes, 3),
    ]
    if total_faltas == 0 and total_participacoes < 3:
        metas.insert(3, ("cem_por_cento", total_participacoes, 3))

    ordem = {medalha["id"]: indice for indice, medalha in enumerate(MEDALHAS)}
    itens: list[dict[str, Any]] = []
    for medalha_id, atual, alvo in metas:
        if atual >= alvo:
            continue
        base = MEDALHAS_POR_ID[medalha_id]
        percentual = int(round(atual / alvo * 100))
        itens.append(
            {
                **base,
                "atual": atual,
                "alvo": alvo,
                "restante": alvo - atual,
                "percentual": max(0, min(100, percentual)),
            }
        )
    itens.sort(key=lambda item: (-item["percentual"], ordem[item["id"]]))
    return itens


def proxima_medalha(
    serviu: Any,
    substituicoes: Any,
    faltas: Any,
    total_registros: Any = None,
    reunioes_presentes: Any = 0,
) -> dict[str, Any] | None:
    """Devolve a medalha mais próxima de ser conquistada, ou ``None``."""
    progresso = progresso_medalhas(
        serviu, substituicoes, faltas, total_registros, reunioes_presentes
    )
    return progresso[0] if progresso else None


def nomes_medalhas(medalhas: Any) -> list[str]:
    """Extrai os nomes das medalhas de uma lista de dicts (ou strings)."""
    nomes: list[str] = []
    for medalha in medalhas or []:
        if isinstance(medalha, dict):
            nome = medalha.get("nome") or medalha.get("id") or ""
        else:
            nome = str(medalha or "")
        nome = str(nome).strip()
        if nome:
            nomes.append(nome)
    return nomes
