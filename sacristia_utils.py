# -*- coding: utf-8 -*-
"""Funções puras da aba Sacristia & Caixa.

Reúne utilitários sem dependência de Streamlit ou do banco:

- filtros e resumos do livro-caixa (período, tipo, busca, categoria, mês);
- acompanhamento de campanhas/metas;
- cálculo do estoque físico de vestes (disponível, em uso, em lavagem,
  tamanhos faltando);
- montagem dos tamanhos necessários para separar as vestes de uma missa
  (checklist por celebração).
"""

from __future__ import annotations

import unicodedata
from datetime import date, datetime
from typing import Any, Iterable, Mapping, Sequence

TIPOS_VESTE = ("Túnica", "Sobrepeliz")
TAMANHOS_ESTOQUE = ("PP", "P", "M", "G", "GG")
TAMANHO_NAO_INFORMADO = "Não informada"
TAMANHO_PROPRIO = "Própria"

TIPOS_MOVIMENTO = ("Entrada", "Saída")


def _sem_acento(texto: Any) -> str:
    base = unicodedata.normalize("NFKD", str(texto or ""))
    return "".join(c for c in base if not unicodedata.combining(c)).casefold().strip()


def _texto(valor: Any) -> str:
    if valor is None:
        return ""
    return " ".join(str(valor).split())


def _parse_data(valor: Any) -> date | None:
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    texto = _texto(valor)
    if not texto:
        return None
    for formato in ("%Y-%m-%d", "%d/%m/%Y"):
        recorte = texto[:10]
        try:
            return datetime.strptime(recorte, formato).date()
        except ValueError:
            continue
    return None


def _valor_movimento(movimento: Mapping[str, Any]) -> float | None:
    bruto = movimento.get("valor")
    if bruto is None or isinstance(bruto, bool):
        return None
    try:
        if isinstance(bruto, str):
            texto = bruto.replace("R$", "").replace(" ", "").strip()
            if "," in texto:
                texto = texto.replace(".", "").replace(",", ".")
            numero = float(texto)
        else:
            numero = float(bruto)
    except (TypeError, ValueError):
        return None
    if numero != numero or numero in (float("inf"), float("-inf")):
        return None
    return round(numero, 2)


def _id_campanha(movimento: Mapping[str, Any]) -> int | None:
    bruto = movimento.get("campanha_id")
    if bruto is None or bruto == "" or isinstance(bruto, bool):
        return None
    try:
        return int(bruto)
    except (TypeError, ValueError):
        return None


def filtrar_movimentos(
    movimentos: Sequence[Mapping[str, Any]],
    *,
    data_inicio: Any = None,
    data_fim: Any = None,
    tipo: str | None = None,
    busca: str | None = None,
    categoria: str | None = None,
    campanha_id: int | None = None,
) -> list[dict[str, Any]]:
    """Filtra os movimentos do caixa por período, tipo, busca e categoria.

    As datas de início/fim são inclusivas e aceitam ``date``, ISO
    (``AAAA-MM-DD``) ou ``DD/MM/AAAA``. ``tipo`` vazio, ``None`` ou ``"Todos"``
    ignora o filtro; ``categoria`` vazia, ``None`` ou ``"Todas"`` idem.
    """
    inicio = _parse_data(data_inicio) if data_inicio not in (None, "") else None
    fim = _parse_data(data_fim) if data_fim not in (None, "") else None
    tipo_norm = _sem_acento(tipo) if tipo not in (None, "", "Todos", "Todas") else ""
    categoria_norm = (
        _sem_acento(categoria)
        if categoria not in (None, "", "Todas", "Todos")
        else ""
    )
    termo = _sem_acento(busca)
    campanha_filtro = None
    if campanha_id not in (None, "", 0):
        try:
            campanha_filtro = int(campanha_id)
        except (TypeError, ValueError):
            campanha_filtro = None

    filtrados: list[dict[str, Any]] = []
    for movimento in movimentos:
        data_mov = _parse_data(movimento.get("data_movimento"))
        if inicio is not None:
            if data_mov is None or data_mov < inicio:
                continue
        if fim is not None:
            if data_mov is None or data_mov > fim:
                continue
        if tipo_norm:
            if _sem_acento(movimento.get("tipo")) != tipo_norm:
                continue
        if categoria_norm:
            if _sem_acento(movimento.get("categoria") or "Geral") != categoria_norm:
                continue
        if campanha_filtro is not None:
            if _id_campanha(movimento) != campanha_filtro:
                continue
        if termo:
            alvo = " ".join(
                _sem_acento(movimento.get(campo))
                for campo in (
                    "descricao",
                    "responsavel",
                    "categoria",
                    "forma_pagamento",
                    "comprovante",
                )
            )
            if termo not in alvo:
                continue
        filtrados.append(dict(movimento))
    return filtrados


def resumo_periodo(movimentos: Sequence[Mapping[str, Any]]) -> dict[str, float]:
    """Totais de entradas, saídas e saldo de uma lista já filtrada."""
    entradas = 0.0
    saidas = 0.0
    for movimento in movimentos:
        valor = _valor_movimento(movimento)
        if valor is None:
            continue
        tipo = movimento.get("tipo")
        if tipo == "Entrada":
            entradas += valor
        elif tipo == "Saída":
            saidas += valor
    entradas = round(entradas, 2)
    saidas = round(saidas, 2)
    return {
        "total_entradas": entradas,
        "total_saidas": saidas,
        "saldo": round(entradas - saidas, 2),
    }


def saldo_anterior(
    movimentos: Sequence[Mapping[str, Any]], data_inicio: Any
) -> float:
    """Saldo acumulado de todos os movimentos anteriores a ``data_inicio``."""
    inicio = _parse_data(data_inicio)
    if inicio is None:
        return 0.0
    anteriores = [
        m
        for m in movimentos
        if (data_mov := _parse_data(m.get("data_movimento"))) is not None
        and data_mov < inicio
    ]
    return resumo_periodo(anteriores)["saldo"]


def resumo_mensal(
    movimentos: Sequence[Mapping[str, Any]], ano: int, mes: int
) -> dict[str, Any]:
    """Resumo do mês com saldo anterior, entradas, saídas e saldo final.

    Devolve também ``movimentos`` (do mês, em ordem cronológica) e o rótulo do
    período. Movimentos com data inválida são ignorados nos totais do mês.
    """
    ano_i = int(ano)
    mes_i = int(mes)
    if not 1 <= mes_i <= 12:
        raise ValueError("Mês inválido.")
    inicio_mes = date(ano_i, mes_i, 1)
    if mes_i == 12:
        proximo_mes = date(ano_i + 1, 1, 1)
    else:
        proximo_mes = date(ano_i, mes_i + 1, 1)

    anteriores: list[Mapping[str, Any]] = []
    do_mes: list[dict[str, Any]] = []
    for movimento in movimentos:
        data_mov = _parse_data(movimento.get("data_movimento"))
        if data_mov is None:
            continue
        if data_mov < inicio_mes:
            anteriores.append(movimento)
        elif data_mov < proximo_mes:
            do_mes.append(dict(movimento))

    def _chave_ordem(movimento: Mapping[str, Any]) -> tuple[date, int]:
        data_ordem = _parse_data(movimento.get("data_movimento")) or date.min
        id_bruto = movimento.get("id")
        try:
            id_ordem = int(id_bruto) if not isinstance(id_bruto, bool) else 0
        except (TypeError, ValueError):
            id_ordem = 0
        return (data_ordem, id_ordem)

    do_mes.sort(key=_chave_ordem)
    saldo_ant = resumo_periodo(anteriores)["saldo"]
    totais = resumo_periodo(do_mes)
    saldo_final = round(
        saldo_ant + totais["total_entradas"] - totais["total_saidas"], 2
    )
    return {
        "ano": ano_i,
        "mes": mes_i,
        "inicio": inicio_mes.isoformat(),
        "fim": (proximo_mes.fromordinal(proximo_mes.toordinal() - 1)).isoformat(),
        "saldo_anterior": saldo_ant,
        "total_entradas": totais["total_entradas"],
        "total_saidas": totais["total_saidas"],
        "saldo_final": saldo_final,
        "movimentos": do_mes,
    }


def totais_por_categoria(
    movimentos: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Resumo de entradas/saídas agrupado por categoria (maior volume primeiro)."""
    mapa: dict[str, dict[str, Any]] = {}
    for movimento in movimentos:
        valor = _valor_movimento(movimento)
        if valor is None:
            continue
        tipo = movimento.get("tipo")
        if tipo not in TIPOS_MOVIMENTO:
            continue
        categoria = _texto(movimento.get("categoria")) or "Geral"
        item = mapa.setdefault(
            categoria,
            {"categoria": categoria, "entradas": 0.0, "saidas": 0.0, "total": 0.0},
        )
        if tipo == "Entrada":
            item["entradas"] += valor
        else:
            item["saidas"] += valor
        item["total"] += valor
    linhas = []
    for item in mapa.values():
        linhas.append(
            {
                "categoria": item["categoria"],
                "entradas": round(item["entradas"], 2),
                "saidas": round(item["saidas"], 2),
                "total": round(item["total"], 2),
            }
        )
    linhas.sort(key=lambda l: (-l["total"], _sem_acento(l["categoria"])))
    return linhas


def resumo_campanha(
    campanha: Mapping[str, Any], movimentos: Sequence[Mapping[str, Any]]
) -> dict[str, Any]:
    """Acompanhamento de uma campanha/meta (só entradas vinculadas contam)."""
    try:
        cid = int(campanha.get("id"))
    except (TypeError, ValueError):
        cid = 0
    meta = _valor_movimento({"valor": campanha.get("meta")}) or 0.0
    arrecadado = 0.0
    quantidade = 0
    for movimento in movimentos:
        if _id_campanha(movimento) != cid:
            continue
        if movimento.get("tipo") != "Entrada":
            continue
        valor = _valor_movimento(movimento)
        if valor is None:
            continue
        arrecadado += valor
        quantidade += 1
    arrecadado = round(arrecadado, 2)
    if meta > 0:
        percentual = round((arrecadado / meta) * 100, 1)
        restante = round(max(0.0, meta - arrecadado), 2)
        atingida = arrecadado >= meta
    else:
        percentual = 100.0 if arrecadado > 0 else 0.0
        restante = 0.0
        atingida = arrecadado > 0
    return {
        "id": cid,
        "nome": _texto(campanha.get("nome")),
        "meta": round(meta, 2),
        "arrecadado": arrecadado,
        "percentual": percentual,
        "restante": restante,
        "atingida": atingida,
        "quantidade": quantidade,
        "ativa": bool(int(campanha.get("ativo") or 0)),
    }


def _tamanho_estoque(tipo_veste: str, coroinha: Mapping[str, Any]) -> str:
    campo = "tamanho_tunica" if tipo_veste == "Túnica" else "tamanho_sobrepeliz"
    return _texto(coroinha.get(campo)) or TAMANHO_NAO_INFORMADO


def calcular_estoque_vestes(
    coroinhas: Sequence[Mapping[str, Any]],
    estoque: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    """Calcula estoque físico x uso por tipo de veste e tamanho.

    Considera apenas coroinhas ativos e tamanhos de estoque (PP..GG). Cada
    linha retorna ``total``, ``em_uso``, ``em_lavagem``, ``disponivel``
    (total - em uso - lavagem) e ``faltando`` (quando o uso+lavagem supera o
    estoque). ``Própria`` e ``Não informada`` não entram na contagem de estoque.
    """
    ativos = [c for c in coroinhas if int(c.get("ativo") or 0) == 1]
    por_chave: dict[tuple[str, str], dict[str, Any]] = {}
    for registro in estoque:
        tipo = _texto(registro.get("tipo_veste"))
        if tipo not in TIPOS_VESTE:
            continue
        tamanho = _texto(registro.get("tamanho")).upper()
        if tamanho not in TAMANHOS_ESTOQUE:
            continue
        try:
            quantidade = max(0, int(registro.get("quantidade") or 0))
        except (TypeError, ValueError):
            quantidade = 0
        try:
            lavagem = max(0, int(registro.get("em_lavagem") or 0))
        except (TypeError, ValueError):
            lavagem = 0
        por_chave[(tipo, tamanho)] = {
            "tipo_veste": tipo,
            "tamanho": tamanho,
            "total": quantidade,
            "em_lavagem": lavagem,
        }

    uso: dict[tuple[str, str], int] = {}
    sem_tamanho: dict[str, int] = {tipo: 0 for tipo in TIPOS_VESTE}
    proprias: dict[str, int] = {tipo: 0 for tipo in TIPOS_VESTE}
    for coroinha in ativos:
        for tipo in TIPOS_VESTE:
            tamanho = _tamanho_estoque(tipo, coroinha)
            chave_norm = tamanho.upper()
            if chave_norm == TAMANHO_PROPRIO.upper():
                proprias[tipo] += 1
            elif chave_norm in TAMANHOS_ESTOQUE:
                uso[(tipo, chave_norm)] = uso.get((tipo, chave_norm), 0) + 1
            else:
                sem_tamanho[tipo] += 1

    linhas: list[dict[str, Any]] = []
    alertas: list[str] = []
    for tipo in TIPOS_VESTE:
        for tamanho in TAMANHOS_ESTOQUE:
            base = por_chave.get(
                (tipo, tamanho),
                {
                    "tipo_veste": tipo,
                    "tamanho": tamanho,
                    "total": 0,
                    "em_lavagem": 0,
                },
            )
            total = int(base["total"])
            em_lavagem = int(base["em_lavagem"])
            em_uso = int(uso.get((tipo, tamanho), 0))
            disponivel = total - em_uso - em_lavagem
            necessidade = em_uso + em_lavagem
            faltando = max(0, necessidade - total)
            alerta = None
            if faltando > 0:
                alerta = (
                    f"{tipo} tam. {tamanho}: faltam {faltando} "
                    f"(estoque {total}, em uso {em_uso}, lavagem {em_lavagem})."
                )
                alertas.append(alerta)
            elif disponivel == 0 and (em_uso or em_lavagem):
                alerta = (
                    f"{tipo} tam. {tamanho}: nenhuma unidade disponível "
                    f"(estoque {total})."
                )
                alertas.append(alerta)
            linhas.append(
                {
                    "tipo_veste": tipo,
                    "tamanho": tamanho,
                    "total": total,
                    "em_uso": em_uso,
                    "em_lavagem": em_lavagem,
                    "disponivel": disponivel,
                    "faltando": faltando,
                    "alerta": alerta,
                }
            )

    total_estoque = sum(l["total"] for l in linhas)
    total_em_uso = sum(l["em_uso"] for l in linhas)
    total_lavagem = sum(l["em_lavagem"] for l in linhas)
    total_disponivel = sum(l["disponivel"] for l in linhas)
    return {
        "linhas": linhas,
        "alertas": alertas,
        "sem_tamanho": sem_tamanho,
        "proprias": proprias,
        "totais": {
            "estoque": total_estoque,
            "em_uso": total_em_uso,
            "em_lavagem": total_lavagem,
            "disponivel": total_disponivel,
            "faltando": sum(l["faltando"] for l in linhas),
        },
    }


def tamanhos_necessarios_escala(
    participacoes: Iterable[Mapping[str, Any]],
    coroinhas_por_id: Mapping[Any, Mapping[str, Any]],
) -> dict[str, Any]:
    """Monta a lista de vestes necessárias para separar antes da celebração.

    Para cada participação (escalado) busca o tamanho de túnica e de sobrepeliz
    no cadastro do coroinha. Devolve ``itens`` (na ordem recebida),
    ``contagem`` por tipo/tamanho, ``proprias`` por tipo e ``sem_informacao``
    (nomes sem tamanho cadastrado).
    """
    itens: list[dict[str, Any]] = []
    contagem: dict[str, dict[str, int]] = {tipo: {} for tipo in TIPOS_VESTE}
    proprias: dict[str, int] = {tipo: 0 for tipo in TIPOS_VESTE}
    sem_informacao: list[str] = []
    vistos: set[tuple[Any, str]] = set()

    for participacao in participacoes:
        cid = participacao.get("coroinha_id")
        try:
            cid_int = int(cid) if cid is not None else None
        except (TypeError, ValueError):
            cid_int = None
        dados = coroinhas_por_id.get(cid_int) or coroinhas_por_id.get(cid) or {}
        nome = _texto(participacao.get("nome")) or _texto(dados.get("nome")) or "—"
        funcao = _texto(participacao.get("funcao"))
        tamanhos: dict[str, str] = {}
        faltou_informacao = False
        for tipo in TIPOS_VESTE:
            valor = _texto(dados.get("tamanho_tunica" if tipo == "Túnica" else "tamanho_sobrepeliz"))
            valor = valor or TAMANHO_NAO_INFORMADO
            tamanhos[tipo] = valor
            chave_valor = valor.upper()
            chave_contagem = (cid if cid is not None else nome, tipo)
            if chave_valor == TAMANHO_PROPRIO.upper():
                if chave_contagem not in vistos:
                    proprias[tipo] += 1
            elif chave_valor in TAMANHOS_ESTOQUE:
                if chave_contagem not in vistos:
                    contagem[tipo][chave_valor] = (
                        contagem[tipo].get(chave_valor, 0) + 1
                    )
            else:
                faltou_informacao = True
            vistos.add(chave_contagem)
        if faltou_informacao and nome not in sem_informacao:
            sem_informacao.append(nome)
        itens.append(
            {
                "coroinha_id": cid_int if cid_int is not None else cid,
                "nome": nome,
                "funcao": funcao,
                "tamanho_tunica": tamanhos["Túnica"],
                "tamanho_sobrepeliz": tamanhos["Sobrepeliz"],
            }
        )
    return {
        "itens": itens,
        "contagem": contagem,
        "proprias": proprias,
        "sem_informacao": sem_informacao,
    }
