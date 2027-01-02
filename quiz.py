# -*- coding: utf-8 -*-
"""Banco de perguntas e lógica do Quiz dos Coroinhas.

Módulo sem dependências de Streamlit: reexporta as **82 perguntas** de
``quiz_data.py`` (organizadas em três níveis), sorteia 5 perguntas por rodada
(com alternativas embaralhadas) e corrige as respostas.
"""

from __future__ import annotations

import random
from typing import Any, Iterable, Mapping

from quiz_data import (
    NIVEL_FORMACAO,
    NIVEL_INICIANTE,
    NIVEL_VETERANOS,
    NIVEIS_QUIZ,
    PERGUNTAS,
)

__all__ = [
    "NIVEL_FORMACAO",
    "NIVEL_INICIANTE",
    "NIVEL_VETERANOS",
    "NIVEIS_QUIZ",
    "PERGUNTAS",
    "QUANTIDADE_POR_RODADA",
    "calcular_acertos",
    "corrigir_resposta",
    "montar_perguntas_por_ids",
    "perguntas_do_nivel",
    "sortear_perguntas",
]

QUANTIDADE_POR_RODADA = 5


def perguntas_do_nivel(nivel: str | None = None) -> list[tuple[int, dict[str, Any]]]:
    """Devolve pares ``(id, pergunta)`` do nível informado (ou todas)."""
    if nivel is None:
        return list(enumerate(PERGUNTAS))
    if nivel not in NIVEIS_QUIZ:
        raise ValueError(f"Nível inválido: {nivel!r}.")
    return [
        (indice, pergunta)
        for indice, pergunta in enumerate(PERGUNTAS)
        if pergunta.get("nivel") == nivel
    ]


def sortear_perguntas(
    quantidade: int = QUANTIDADE_POR_RODADA,
    rng: random.Random | Any | None = None,
    nivel: str | None = None,
) -> list[dict[str, Any]]:
    """Sortea ``quantidade`` perguntas distintas e embaralha suas alternativas.

    ``nivel`` pode ser ``None`` (todos os níveis) ou um dos rótulos de
    :data:`NIVEIS_QUIZ`. Devolve uma lista de dicionários independentes (não
    altera ``PERGUNTAS``) com as chaves ``id``, ``nivel``, ``pergunta``,
    ``alternativas``, ``correta`` e ``explicacao``; ``correta`` aponta para o
    índice já embaralhado.
    """
    try:
        total = int(quantidade)
    except (TypeError, ValueError) as exc:
        raise ValueError(
            f"Quantidade de perguntas inválida: {quantidade!r}."
        ) from exc

    disponiveis = perguntas_do_nivel(nivel)
    if total < 1 or total > len(disponiveis):
        raise ValueError(
            f"A quantidade de perguntas deve estar entre 1 e {len(disponiveis)}."
        )
    gerador = rng if rng is not None else random
    escolhidos = gerador.sample(range(len(disponiveis)), total)
    rodada: list[dict[str, Any]] = []
    for posicao in escolhidos:
        indice, base = disponiveis[posicao]
        opcoes = list(enumerate(base["alternativas"]))
        gerador.shuffle(opcoes)
        alternativas = [texto for _, texto in opcoes]
        correta = next(
            posicao_opcao
            for posicao_opcao, (original, _) in enumerate(opcoes)
            if original == base["correta"]
        )
        rodada.append(
            {
                "id": indice,
                "nivel": base.get("nivel"),
                "pergunta": base["pergunta"],
                "alternativas": alternativas,
                "correta": correta,
                "explicacao": base["explicacao"],
            }
        )
    return rodada


def montar_perguntas_por_ids(
    ids: Iterable[Any],
    rng: random.Random | Any | None = None,
) -> list[dict[str, Any]]:
    """Monta perguntas específicas (ex.: refazer só as erradas), embaralhando
    as alternativas. Ignora ids inválidos/repetidos e preserva a ordem recebida.
    """
    gerador = rng if rng is not None else random
    vistos: set[int] = set()
    rodada: list[dict[str, Any]] = []
    for valor in ids or ():
        if isinstance(valor, bool):
            continue
        try:
            indice = int(valor)
        except (TypeError, ValueError):
            continue
        if not 0 <= indice < len(PERGUNTAS) or indice in vistos:
            continue
        vistos.add(indice)
        base = PERGUNTAS[indice]
        opcoes = list(enumerate(base["alternativas"]))
        gerador.shuffle(opcoes)
        alternativas = [texto for _, texto in opcoes]
        correta = next(
            posicao
            for posicao, (original, _) in enumerate(opcoes)
            if original == base["correta"]
        )
        rodada.append(
            {
                "id": indice,
                "nivel": base.get("nivel"),
                "pergunta": base["pergunta"],
                "alternativas": alternativas,
                "correta": correta,
                "explicacao": base["explicacao"],
            }
        )
    return rodada


def corrigir_resposta(pergunta: Mapping[str, Any], escolha: Any) -> bool:
    """Devolve ``True`` se a alternativa escolhida for a correta."""
    if escolha is None or isinstance(escolha, bool):
        return False
    try:
        indice = int(escolha)
    except (TypeError, ValueError):
        return False
    alternativas = pergunta.get("alternativas") or ()
    if not 0 <= indice < len(alternativas):
        return False
    try:
        correta = int(pergunta.get("correta"))
    except (TypeError, ValueError):
        return False
    return indice == correta


def calcular_acertos(respostas: Iterable[Any]) -> int:
    """Conta quantas respostas booleanas deram certo."""
    return sum(1 for resposta in respostas if bool(resposta))
