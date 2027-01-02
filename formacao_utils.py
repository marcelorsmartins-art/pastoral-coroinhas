# -*- coding: utf-8 -*-
"""Funções puras da aba Formação & Quiz.

Módulo sem dependências de Streamlit: concentra o mapeamento das 82 perguntas
do Quiz para os itens do Guia de Formação, a busca sem acentos, o mini-quiz
por categoria, o progresso de estudo dos 45 itens e as estatísticas do
histórico de tentativas (evolução, melhor resultado, taxa por nível e perguntas
mais erradas), além do cálculo do limite diário de pontos.
"""

from __future__ import annotations

import json
import random
import re
import unicodedata
from functools import lru_cache
from typing import Any, Iterable, Mapping, Sequence

import formacao
from quiz_data import NIVEIS_QUIZ, PERGUNTAS

LIMITE_PONTOS_DIA = 10
TOTAL_ITENS_GUIA = sum(
    len(categoria["itens"]) for categoria in formacao.CATEGORIAS_GUIA
)
STATUS_GUIA_VALIDOS = ("estudei", "revisar")


# ---------------------------------------------------------------------------
# Mapeamento pergunta do Quiz -> item do Guia de Formação
# ---------------------------------------------------------------------------

# Cada chave é o índice da pergunta em ``quiz_data.PERGUNTAS`` (0 a 81) e o
# valor é ``(categoria_id, nome_do_item)``. Assim o botão "Estudar no Guia"
# leva o coroinha exatamente ao conteúdo que explica aquela pergunta.
MAPA_GUIA_PERGUNTAS: dict[int, tuple[str, str]] = {
    0: ("objetos_ritos", "Turíbulo"),
    1: ("objetos_ritos", "Naveta"),
    2: ("utensilios_eucaristia", "Galhetas"),
    3: ("utensilios_eucaristia", "Corporal, Sanguíneo e Pala"),
    4: ("utensilios_eucaristia", "Corporal, Sanguíneo e Pala"),
    5: ("utensilios_eucaristia", "Corporal, Sanguíneo e Pala"),
    6: ("objetos_ritos", "Lavabo"),
    7: ("mobiliario_livros", "Credência"),
    8: ("mobiliario_livros", "Missal Romano"),
    9: ("cores", "Verde"),
    10: ("cores", "Roxo"),
    11: ("cores", "Branco/Dourado"),
    12: ("cores", "Vermelho"),
    13: ("cores", "Rosa"),
    14: ("objetos_ritos", "Turíbulo"),
    15: ("utensilios_eucaristia", "Cálice"),
    16: ("utensilios_eucaristia", "Patena"),
    17: ("utensilios_eucaristia", "Âmbula"),
    18: ("utensilios_eucaristia", "Ostensório (Custódia)"),
    19: ("utensilios_eucaristia", "Hóstia"),
    20: ("mobiliario_livros", "Sacrário (Tabernáculo)"),
    21: ("mobiliario_livros", "Altar e Pedra D'Ara"),
    22: ("mobiliario_livros", "Ambão"),
    23: ("mobiliario_livros", "Presbitério e Sacristia"),
    24: ("vestes", "Alva ou Túnica"),
    25: ("vestes", "Cíngulo"),
    26: ("vestes", "Estola"),
    27: ("vestes", "Casula"),
    28: ("vestes", "Dalmática"),
    29: ("vestes", "Batina e Sobrepeliz"),
    30: ("objetos_ritos", "Caldeirinha e Asperges"),
    31: ("objetos_ritos", "Sineta / Carrilhão"),
    32: ("objetos_ritos", "Crucifixo / Cruz Processional"),
    33: ("objetos_ritos", "Velas e Castiçais"),
    34: ("mobiliario_livros", "Presbitério e Sacristia"),
    35: ("partes_missa", "Ritos Iniciais"),
    36: ("partes_missa", "Ofertório"),
    37: ("partes_missa", "Consagração"),
    38: ("partes_missa", "Consagração"),
    39: ("partes_missa", "Comunhão"),
    40: ("partes_missa", "Comunhão"),
    41: ("partes_missa", "Comunhão"),
    42: ("partes_missa", "Ritos Finais"),
    43: ("partes_missa", "Ritos Finais"),
    44: ("partes_missa", "Ritos Finais"),
    45: ("cores", "Preto"),
    46: ("mobiliario_livros", "Evangeliário"),
    47: ("utensilios_eucaristia", "Teca"),
    48: ("utensilios_eucaristia", "Cibório"),
    49: ("objetos_ritos", "Lavabo"),
    50: ("mobiliario_livros", "Lecionário"),
    51: ("mobiliario_livros", "Altar e Pedra D'Ara"),
    52: ("vestes", "Amito"),
    53: ("objetos_ritos", "Vasos dos Santos Óleos"),
    54: ("mobiliario_livros", "Faldistório"),
    55: ("utensilios_eucaristia", "Hóstia"),
    56: ("partes_missa", "Consagração"),
    57: ("partes_missa", "Consagração"),
    58: ("mobiliario_livros", "Lecionário"),
    59: ("partes_missa", "Ritos Iniciais"),
    60: ("mobiliario_livros", "Missal Romano"),
    61: ("mobiliario_livros", "Evangeliário"),
    62: ("mobiliario_livros", "Evangeliário"),
    63: ("mobiliario_livros", "Presbitério e Sacristia"),
    64: ("vestes", "Amito"),
    65: ("vestes", "Batina e Sobrepeliz"),
    66: ("objetos_ritos", "Sineta / Carrilhão"),
    67: ("partes_missa", "Ritos Finais"),
    68: ("mobiliario_livros", "Credência"),
    69: ("partes_missa", "Ritos Iniciais"),
    70: ("partes_missa", "Liturgia da Palavra"),
    71: ("partes_missa", "Liturgia da Palavra"),
    72: ("partes_missa", "Ofertório"),
    73: ("partes_missa", "Ritos Finais"),
    74: ("partes_missa", "Ritos Finais"),
    75: ("utensilios_eucaristia", "Cibório"),
    76: ("vestes", "Batina e Sobrepeliz"),
    77: ("objetos_ritos", "Naveta"),
    78: ("objetos_ritos", "Turíbulo"),
    79: ("utensilios_eucaristia", "Ostensório (Custódia)"),
    80: ("utensilios_eucaristia", "Patena"),
    81: ("utensilios_eucaristia", "Corporal, Sanguíneo e Pala"),
}


# ---------------------------------------------------------------------------
# Normalização e itens do Guia
# ---------------------------------------------------------------------------

def normalizar(texto: Any) -> str:
    """Minúsculas e sem acentos, para buscas e comparações tolerantes."""
    base = unicodedata.normalize("NFKD", str(texto or "").strip().casefold())
    return "".join(ch for ch in base if not unicodedata.combining(ch))


def _slug_item(nome: Any) -> str:
    chave = re.sub(r"[^a-z0-9]+", "_", normalizar(nome)).strip("_")
    return chave or "item"


def item_id_guia(categoria_id: str, nome_item: Any) -> str:
    """Identificador estável de um item do guia (ex.: ``cores::verde``)."""
    return f"{str(categoria_id).strip()}::{_slug_item(nome_item)}"


def _categorias_por_id() -> dict[str, dict[str, Any]]:
    return {str(categoria["id"]): categoria for categoria in formacao.CATEGORIAS_GUIA}


@lru_cache(maxsize=1)
def _itens_guia_cache() -> tuple[dict[str, Any], ...]:
    itens: list[dict[str, Any]] = []
    for categoria in formacao.CATEGORIAS_GUIA:
        for item in categoria["itens"]:
            itens.append(
                {
                    "id": item_id_guia(categoria["id"], item["nome"]),
                    "categoria_id": str(categoria["id"]),
                    "categoria_titulo": str(categoria["titulo"]),
                    "categoria_icone": str(categoria.get("icone") or ""),
                    "nome": str(item["nome"]),
                    "icone": str(item.get("icone") or ""),
                    "imagem": item.get("imagem"),
                    "descricao": str(item.get("descricao") or ""),
                    "quando": item.get("quando"),
                    "cor_hex": item.get("cor_hex"),
                }
            )
    return tuple(itens)


def todos_itens_guia() -> list[dict[str, Any]]:
    """Lista plana (cópia) dos 45 itens do Guia com metadados da categoria."""
    return [dict(item) for item in _itens_guia_cache()]


def item_guia_por_id(item_id: Any) -> dict[str, Any] | None:
    """Devolve o item do guia pelo id estável (ou ``None``)."""
    chave = str(item_id or "").strip()
    for item in _itens_guia_cache():
        if item["id"] == chave:
            return dict(item)
    return None


def _validar_categoria_id(categoria_id: Any) -> str | None:
    chave = str(categoria_id or "").strip()
    if not chave or chave.casefold() in ("todas", "todos", "all"):
        return None
    categorias = _categorias_por_id()
    if chave not in categorias:
        raise ValueError(f"Categoria do guia inválida: {categoria_id!r}.")
    return chave


def buscar_itens_guia(
    termo: Any = "", categoria_id: Any = None
) -> list[dict[str, Any]]:
    """Busca itens do guia sem acentos, com filtro opcional por categoria.

    Todos os termos digitados (separados por espaço) precisam aparecer no nome,
    descrição, "quando" ou título da categoria. Devolve uma lista de cópias com
    as chaves ``id``, ``categoria_id``, ``categoria_titulo``, ``nome``,
    ``descricao``, ``quando`` etc.
    """
    categoria = _validar_categoria_id(categoria_id)
    tokens = [t for t in normalizar(termo).split() if t]
    resultados: list[dict[str, Any]] = []
    for item in _itens_guia_cache():
        if categoria and item["categoria_id"] != categoria:
            continue
        if tokens:
            texto = normalizar(
                " ".join(
                    (
                        item["nome"],
                        item["descricao"],
                        str(item.get("quando") or ""),
                        item["categoria_titulo"],
                    )
                )
            )
            if not all(token in texto for token in tokens):
                continue
        resultados.append(dict(item))
    return resultados


def mapa_pergunta_guia(indice_pergunta: Any) -> dict[str, Any] | None:
    """Devolve o item do guia que explica a pergunta do Quiz (ou ``None``)."""
    try:
        indice = int(indice_pergunta)
    except (TypeError, ValueError):
        return None
    referencia = MAPA_GUIA_PERGUNTAS.get(indice)
    if referencia is None or not (0 <= indice < len(PERGUNTAS)):
        return None
    categoria_id, nome_item = referencia
    categoria = _categorias_por_id().get(categoria_id)
    if categoria is None:
        return None
    item = next(
        (i for i in categoria["itens"] if i.get("nome") == nome_item),
        None,
    )
    pergunta = PERGUNTAS[indice]
    return {
        "pergunta_id": indice,
        "pergunta": str(pergunta.get("pergunta") or ""),
        "nivel": str(pergunta.get("nivel") or ""),
        "categoria_id": categoria_id,
        "categoria_titulo": str(categoria["titulo"]),
        "item_id": item_id_guia(categoria_id, nome_item),
        "item_nome": nome_item,
        "item": dict(item) if item is not None else None,
    }


def perguntas_da_categoria(categoria_id: str) -> list[tuple[int, dict[str, Any]]]:
    """Pares ``(índice, pergunta)`` do banco do Quiz mapeados na categoria."""
    categoria = _validar_categoria_id(categoria_id)
    if categoria is None:
        raise ValueError("Informe uma categoria válida para o mini-quiz.")
    resultado: list[tuple[int, dict[str, Any]]] = []
    for indice, pergunta in enumerate(PERGUNTAS):
        referencia = MAPA_GUIA_PERGUNTAS.get(indice)
        if referencia and referencia[0] == categoria:
            resultado.append((indice, pergunta))
    return resultado


def _preparar_pergunta(indice: int, gerador: Any) -> dict[str, Any]:
    base = PERGUNTAS[indice]
    opcoes = list(enumerate(base["alternativas"]))
    gerador.shuffle(opcoes)
    alternativas = [texto for _, texto in opcoes]
    correta = next(
        posicao
        for posicao, (original, _) in enumerate(opcoes)
        if original == base["correta"]
    )
    return {
        "id": indice,
        "nivel": base.get("nivel"),
        "pergunta": base["pergunta"],
        "alternativas": alternativas,
        "correta": correta,
        "explicacao": base["explicacao"],
    }


def sortear_mini_quiz(
    categoria_id: str,
    quantidade: int = 3,
    rng: random.Random | Any | None = None,
) -> list[dict[str, Any]]:
    """Sortea de 1 a 3 perguntas rápidas mapeadas para uma categoria do guia."""
    try:
        total = int(quantidade)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Quantidade inválida: {quantidade!r}.") from exc
    disponiveis = perguntas_da_categoria(categoria_id)
    if total < 1 or total > 3:
        raise ValueError("O mini-quiz deve ter entre 1 e 3 perguntas.")
    total = min(total, len(disponiveis))
    gerador = rng if rng is not None else random
    escolhidos = gerador.sample(range(len(disponiveis)), total)
    return [
        _preparar_pergunta(disponiveis[posicao][0], gerador)
        for posicao in escolhidos
    ]


# ---------------------------------------------------------------------------
# Progresso de estudo do Guia
# ---------------------------------------------------------------------------

def progresso_guia(marcacoes: Mapping[str, Any] | None) -> dict[str, Any]:
    """Resumo do progresso nos 45 itens a partir de ``{item_id: status}``.

    Apenas os status ``'estudei'`` ("já estudei") e ``'revisar'`` ("quero
    revisar") contam; os demais valores e ids desconhecidos são ignorados.
    """
    validos = {item["id"] for item in _itens_guia_cache()}
    limpos: dict[str, str] = {}
    if isinstance(marcacoes, Mapping):
        for chave, valor in marcacoes.items():
            status = str(valor or "").strip().casefold()
            if str(chave) in validos and status in STATUS_GUIA_VALIDOS:
                limpos[str(chave)] = status
    estudados = sum(1 for status in limpos.values() if status == "estudei")
    revisar = sum(1 for status in limpos.values() if status == "revisar")
    pendentes = 0 if not validos else len(validos) - len(limpos)
    percentual = (
        round(estudados / len(validos) * 100, 1) if validos else 0.0
    )
    return {
        "total": len(validos),
        "estudados": estudados,
        "revisar": revisar,
        "pendentes": pendentes,
        "percentual": percentual,
        "marcacoes": limpos,
    }


# ---------------------------------------------------------------------------
# Quiz: pontuação justa, histórico e estatísticas
# ---------------------------------------------------------------------------

def percentual_acerto(acertos: Any, total: Any) -> float:
    """Percentual de acertos arredondado em 1 casa (0 se total for 0)."""
    try:
        a = max(0, int(acertos or 0))
        t = max(0, int(total or 0))
    except (TypeError, ValueError):
        return 0.0
    return round((a / t) * 100, 1) if t else 0.0


def calcular_pontos_rodada(
    acertos: Any,
    pontos_ja_hoje: Any = 0,
    *,
    vale_pontos: bool = True,
    limite: int = LIMITE_PONTOS_DIA,
) -> int:
    """Calcula quantos pontos a rodada ainda pode creditar no dia.

    Com ``vale_pontos=False`` ("praticar sem valer pontos") devolve 0. Caso
    contrário devolve o menor valor entre os acertos da rodada e o saldo do
    limite diário (``limite - pontos_ja_hoje``), nunca negativo.
    """
    if not vale_pontos:
        return 0
    try:
        acertos_int = max(0, int(acertos or 0))
        ja_hoje = max(0, int(pontos_ja_hoje or 0))
        limite_int = max(0, int(limite))
    except (TypeError, ValueError):
        return 0
    restante = max(0, limite_int - ja_hoje)
    return min(acertos_int, restante)


def normalizar_tentativa(item: Mapping[str, Any]) -> dict[str, Any]:
    """Normaliza um registro de tentativa (dict vindo do banco/UI)."""
    return _normalizar_tentativa(item)


def _normalizar_tentativa(item: Mapping[str, Any]) -> dict[str, Any]:
    def _inteiro(valor: Any, padrao: int = 0) -> int:
        try:
            return max(0, int(valor))
        except (TypeError, ValueError):
            return padrao

    erros: list[int] = []
    bruto = item.get("erros")
    if bruto is None:
        bruto = item.get("erros_json")
    if isinstance(bruto, str) and bruto.strip():
        try:
            bruto = json.loads(bruto)
        except (TypeError, json.JSONDecodeError):
            bruto = []
    if isinstance(bruto, (list, tuple)):
        for valor in bruto:
            try:
                indice = int(valor)
            except (TypeError, ValueError):
                continue
            if 0 <= indice < len(PERGUNTAS) and indice not in erros:
                erros.append(indice)
    vale = item.get("vale_pontos", 1)
    if isinstance(vale, str):
        vale_bool = vale.strip().casefold() not in ("0", "false", "nao", "não", "")
    else:
        vale_bool = bool(vale)
    return {
        "id": _inteiro(item.get("id")),
        "coroinha_id": _inteiro(item.get("coroinha_id")),
        "data_hora": str(item.get("data_hora") or ""),
        "data_iso": str(item.get("data_iso") or ""),
        "nivel": str(item.get("nivel") or "Todos os níveis"),
        "acertos": _inteiro(item.get("acertos")),
        "total": _inteiro(item.get("total")),
        "vale_pontos": vale_bool,
        "pontos_creditados": _inteiro(item.get("pontos_creditados")),
        "erros": erros,
    }


def estatisticas_quiz(
    tentativas: Iterable[Mapping[str, Any]] | None,
) -> dict[str, Any]:
    """Calcula evolução, melhor resultado, taxa por nível e perguntas erradas."""
    lista = [_normalizar_tentativa(t) for t in (tentativas or [])]
    total_tentativas = len(lista)
    total_acertos = sum(t["acertos"] for t in lista)
    total_perguntas = sum(t["total"] for t in lista)
    percentual_medio = (
        round(total_acertos / total_perguntas * 100, 1)
        if total_perguntas
        else 0.0
    )

    melhor: dict[str, Any] | None = None
    melhor_chave: tuple[float, int, int] | None = None
    evolucao: list[dict[str, Any]] = []
    por_nivel: dict[str, dict[str, Any]] = {}
    contagem_erros: dict[int, int] = {}

    for tentativa in lista:
        percentual = percentual_acerto(tentativa["acertos"], tentativa["total"])
        evolucao.append(
            {
                "data_hora": tentativa["data_hora"],
                "percentual": percentual,
                "acertos": tentativa["acertos"],
                "total": tentativa["total"],
                "nivel": tentativa["nivel"],
                "vale_pontos": tentativa["vale_pontos"],
            }
        )
        chave = (
            percentual,
            tentativa["acertos"],
            tentativa["total"],
        )
        if melhor_chave is None or chave > melhor_chave:
            melhor_chave = chave
            melhor = {
                "acertos": tentativa["acertos"],
                "total": tentativa["total"],
                "percentual": percentual,
                "nivel": tentativa["nivel"],
                "data_hora": tentativa["data_hora"],
            }

        nivel = tentativa["nivel"]
        acumulado = por_nivel.setdefault(
            nivel, {"tentativas": 0, "acertos": 0, "total_perguntas": 0}
        )
        acumulado["tentativas"] += 1
        acumulado["acertos"] += tentativa["acertos"]
        acumulado["total_perguntas"] += tentativa["total"]
        for indice in tentativa["erros"]:
            contagem_erros[indice] = contagem_erros.get(indice, 0) + 1

    for nivel, acumulado in por_nivel.items():
        acumulado["percentual"] = percentual_acerto(
            acumulado["acertos"], acumulado["total_perguntas"]
        )

    # Mantém os níveis na ordem oficial; níveis desconhecidos vão ao final.
    ordem_niveis = list(NIVEIS_QUIZ) + ["Todos os níveis"]
    por_nivel_ordenado = {
        nivel: por_nivel[nivel]
        for nivel in ordem_niveis
        if nivel in por_nivel
    }
    for nivel, acumulado in por_nivel.items():
        if nivel not in por_nivel_ordenado:
            por_nivel_ordenado[nivel] = acumulado

    mais_erradas: list[dict[str, Any]] = []
    for indice, quantidade in sorted(
        contagem_erros.items(), key=lambda par: (-par[1], par[0])
    ):
        if not (0 <= indice < len(PERGUNTAS)):
            continue
        pergunta = PERGUNTAS[indice]
        mais_erradas.append(
            {
                "pergunta_id": indice,
                "pergunta": str(pergunta.get("pergunta") or ""),
                "nivel": str(pergunta.get("nivel") or ""),
                "resposta_correta": str(
                    pergunta["alternativas"][int(pergunta["correta"])]
                ),
                "erros": int(quantidade),
            }
        )

    return {
        "total_tentativas": total_tentativas,
        "total_acertos": total_acertos,
        "total_perguntas": total_perguntas,
        "percentual_medio": percentual_medio,
        "melhor_resultado": melhor,
        "evolucao": evolucao,
        "por_nivel": por_nivel_ordenado,
        "perguntas_mais_erradas": mais_erradas,
    }


__all__ = [
    "LIMITE_PONTOS_DIA",
    "MAPA_GUIA_PERGUNTAS",
    "STATUS_GUIA_VALIDOS",
    "TOTAL_ITENS_GUIA",
    "buscar_itens_guia",
    "calcular_pontos_rodada",
    "estatisticas_quiz",
    "item_guia_por_id",
    "item_id_guia",
    "mapa_pergunta_guia",
    "normalizar",
    "normalizar_tentativa",
    "percentual_acerto",
    "perguntas_da_categoria",
    "progresso_guia",
    "sortear_mini_quiz",
    "todos_itens_guia",
]
