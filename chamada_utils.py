# -*- coding: utf-8 -*-
"""Funções puras (sem Streamlit/banco) da aba Chamada / Presença.

Concentra filtros de escalas e reuniões, resumos de chamada/presença,
candidatos a substituição, painel de frequência por pessoa e utilitários de
busca. Opera sobre as listas de dicionários devolvidas pelo backend
(``database.py`` / ``supabase_backend.py``).
"""

from __future__ import annotations

import unicodedata
from datetime import date, datetime
from typing import Any, Iterable, Mapping, Sequence

META_REUNIOES_MEDALHA = 3
STATUS_CHAMADA = ("Presente", "Faltou", "Substituido")


def _normalizar_texto(texto: Any) -> str:
    """Minúsculas, sem acentos e com espaços simples (para busca/ordenação)."""
    base = unicodedata.normalize("NFKD", str(texto or ""))
    sem_acento = "".join(c for c in base if not unicodedata.combining(c))
    return " ".join(sem_acento.casefold().split())


def _inteiro(valor: Any) -> int:
    try:
        return int(valor or 0)
    except (TypeError, ValueError):
        return 0


def _esta_ativo(coroinha: Mapping[str, Any]) -> bool:
    return _inteiro(coroinha.get("ativo")) == 1


def _interpretar_data(valor: Any) -> date | None:
    if valor is None or valor == "":
        return None
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    texto = str(valor).strip()
    if not texto:
        return None
    for formato in ("%Y-%m-%d", "%d/%m/%Y", "%d/%m/%y"):
        try:
            return datetime.strptime(texto[:10], formato).date()
        except ValueError:
            continue
    raise ValueError(f"Data inválida: {valor!r}. Use AAAA-MM-DD ou DD/MM/AAAA.")


def _iso_ou_none(valor: Any, campo: str = "data") -> str | None:
    data = _interpretar_data(valor)
    return data.isoformat() if data else None


def _data_missa_iso(item: Mapping[str, Any]) -> str | None:
    valor = str(item.get("data_missa") or "").strip()
    if not valor:
        return None
    return valor[:10]


def _em_intervalo(data_iso: str | None, inicio: str | None, fim: str | None) -> bool:
    if not inicio and not fim:
        return True
    if not data_iso:
        return False
    if inicio and data_iso < inicio:
        return False
    if fim and data_iso > fim:
        return False
    return True


def resumo_chamada(participacoes: Iterable[Mapping[str, Any]]) -> dict[str, int]:
    """Conta Presente/Faltou/Substituido nas participações de uma escala."""
    contagem = {"total": 0, "presentes": 0, "faltas": 0, "substituicoes": 0}
    for p in participacoes:
        contagem["total"] += 1
        status = str(p.get("status") or "Presente")
        if status == "Faltou":
            contagem["faltas"] += 1
        elif status == "Substituido":
            contagem["substituicoes"] += 1
        else:
            contagem["presentes"] += 1
    return contagem


def chamada_realizada(escala: Mapping[str, Any]) -> bool:
    """``True`` quando a escala já está marcada como chamada realizada."""
    return _inteiro(escala.get("chamada_realizada")) == 1


def resumo_escala(escala: Mapping[str, Any]) -> dict[str, Any]:
    """Resumo da escala para rótulos (contagens + status da chamada)."""
    total = escala.get("total_participacoes")
    if total is None:
        total = (
            _inteiro(escala.get("total_presentes"))
            + _inteiro(escala.get("total_faltas"))
            + _inteiro(escala.get("total_substituicoes"))
        )
    return {
        "total": _inteiro(total),
        "presentes": _inteiro(escala.get("total_presentes")),
        "faltas": _inteiro(escala.get("total_faltas")),
        "substituicoes": _inteiro(escala.get("total_substituicoes")),
        "chamada_realizada": chamada_realizada(escala),
    }


def listar_capelas_escalas(escalas: Iterable[Mapping[str, Any]]) -> list[str]:
    """Nomes de capelas diferentes presentes nas escalas (ordem alfabética)."""
    por_normalizado: dict[str, str] = {}
    for escala in escalas:
        capela = str(escala.get("capela") or "").strip()
        if not capela:
            continue
        por_normalizado.setdefault(_normalizar_texto(capela), capela)
    return [por_normalizado[chave] for chave in sorted(por_normalizado)]


def filtrar_escalas(
    escalas: Sequence[Mapping[str, Any]],
    capela: Any = None,
    data_inicio: Any = None,
    data_fim: Any = None,
    somente_pendentes: bool = False,
) -> list[dict[str, Any]]:
    """Filtra escalas por capela, período inclusivo e chamadas pendentes."""
    inicio = _iso_ou_none(data_inicio, "data_inicio")
    fim = _iso_ou_none(data_fim, "data_fim")
    if inicio and fim and inicio > fim:
        raise ValueError("A data inicial não pode ser posterior à data final.")
    capela_norm = _normalizar_texto(capela)
    filtrar_capela = capela_norm not in ("", "todas", "todas as capelas")
    resultado: list[dict[str, Any]] = []
    for escala in escalas:
        if filtrar_capela:
            if _normalizar_texto(escala.get("capela")) != capela_norm:
                continue
        if not _em_intervalo(_data_missa_iso(escala), inicio, fim):
            continue
        if somente_pendentes and chamada_realizada(escala):
            continue
        resultado.append(dict(escala))
    return resultado


def coroinhas_disponiveis_substituicao(
    coroinhas: Sequence[Mapping[str, Any]],
    participacoes: Sequence[Mapping[str, Any]],
    coroinha_atual_id: Any = None,
) -> list[dict[str, Any]]:
    """Coroinhas ativos que podem substituir alguém nesta missa.

    Exclui quem já está escalado na mesma escala (qualquer função) e o próprio
    coroinha da vaga.
    """
    ids_ocupados = {
        _inteiro(p.get("coroinha_id"))
        for p in participacoes
        if p.get("coroinha_id") is not None
    }
    if coroinha_atual_id is not None:
        ids_ocupados.add(_inteiro(coroinha_atual_id))
    return [
        dict(c)
        for c in coroinhas
        if _esta_ativo(c) and _inteiro(c.get("id")) not in ids_ocupados
    ]


def texto_substituicao(participacao: Mapping[str, Any]) -> str:
    """Texto amigável da substituição: "Fulano substituiu Beltrano"."""
    substituto = str(participacao.get("nome") or "").strip() or "Coroinha"
    original = str(participacao.get("substituto_de_nome") or "").strip()
    if original:
        return f"{substituto} substituiu {original}"
    return "Serviu como substituto"


def ids_presentes_reuniao(
    presencas: Iterable[Mapping[str, Any]], reuniao_id: Any
) -> list[int]:
    """Ids dos coroinhas marcados como presentes em uma reunião."""
    rid = _inteiro(reuniao_id)
    ids: list[int] = []
    vistos: set[int] = set()
    for p in presencas:
        if _inteiro(p.get("reuniao_id")) != rid:
            continue
        if _inteiro(p.get("presente")) != 1:
            continue
        cid = _inteiro(p.get("coroinha_id"))
        if cid and cid not in vistos:
            vistos.add(cid)
            ids.append(cid)
    return ids


def resumo_reuniao(
    reuniao_id: Any,
    presencas: Sequence[Mapping[str, Any]],
    coroinhas: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    """Presentes, ausentes e percentual de presença de uma reunião/ensaio.

    ``presentes`` inclui todos os registros com ``presente = 1`` (inclusive
    coroinhas hoje inativos que participaram do encontro). ``ausentes`` são os
    coroinhas ativos sem registro de presença. O total é
    ``presentes + ausentes`` (nunca passa de 100%).
    """
    rid = _inteiro(reuniao_id)
    mapa_coroinhas = {
        _inteiro(c.get("id")): c for c in coroinhas if c.get("id") is not None
    }
    nomes_presencas: dict[int, str] = {}
    ids_presentes: list[int] = []
    vistos: set[int] = set()
    for p in presencas:
        if _inteiro(p.get("reuniao_id")) != rid:
            continue
        if _inteiro(p.get("presente")) != 1:
            continue
        cid = _inteiro(p.get("coroinha_id"))
        if not cid or cid in vistos:
            continue
        vistos.add(cid)
        ids_presentes.append(cid)
        nomes_presencas[cid] = str(p.get("nome") or "").strip()

    presentes: list[dict[str, Any]] = []
    for cid in ids_presentes:
        cadastro = mapa_coroinhas.get(cid)
        nome = (
            str(cadastro.get("nome") or "").strip() if cadastro is not None else ""
        ) or nomes_presencas.get(cid) or f"Coroinha {cid}"
        ativo = _esta_ativo(cadastro) if cadastro is not None else False
        presentes.append({"coroinha_id": cid, "nome": nome, "ativo": ativo})
    presentes.sort(
        key=lambda item: (_normalizar_texto(item["nome"]), item["coroinha_id"])
    )

    ausentes: list[dict[str, Any]] = []
    for cid, cadastro in mapa_coroinhas.items():
        if cid in vistos or not _esta_ativo(cadastro):
            continue
        ausentes.append(
            {
                "coroinha_id": cid,
                "nome": str(cadastro.get("nome") or f"Coroinha {cid}"),
                "ativo": True,
            }
        )
    ausentes.sort(
        key=lambda item: (_normalizar_texto(item["nome"]), item["coroinha_id"])
    )

    total = len(presentes) + len(ausentes)
    percentual = round(len(presentes) / total * 100, 1) if total else 0.0
    return {
        "presentes": presentes,
        "ausentes": ausentes,
        "total_presentes": len(presentes),
        "total_ausentes": len(ausentes),
        "total": total,
        "percentual": percentual,
    }


def _data_br_curta(data_iso: Any) -> str:
    """Converte para DD/MM/AAAA sem quebrar a busca em datas malformadas."""
    try:
        data = _interpretar_data(data_iso)
    except ValueError:
        return str(data_iso or "")
    if data is None:
        return str(data_iso or "")
    return data.strftime("%d/%m/%Y")


def filtrar_reunioes(
    reunioes: Sequence[Mapping[str, Any]],
    busca: str = "",
    data_inicio: Any = None,
    data_fim: Any = None,
) -> list[dict[str, Any]]:
    """Filtra reuniões por busca (tema/observações/data) e período."""
    inicio = _iso_ou_none(data_inicio, "data_inicio")
    fim = _iso_ou_none(data_fim, "data_fim")
    if inicio and fim and inicio > fim:
        raise ValueError("A data inicial não pode ser posterior à data final.")
    termos = [t for t in _normalizar_texto(busca).split(" ") if t]
    resultado: list[dict[str, Any]] = []
    for reuniao in reunioes:
        data_iso = str(reuniao.get("data_reuniao") or "").strip()[:10]
        if not _em_intervalo(data_iso or None, inicio, fim):
            continue
        if termos:
            texto_busca = " ".join(
                [
                    str(reuniao.get("tema") or ""),
                    str(reuniao.get("observacoes") or ""),
                    data_iso,
                    _data_br_curta(data_iso),
                ]
            )
            alvo = _normalizar_texto(texto_busca)
            if not all(termo in alvo for termo in termos):
                continue
        resultado.append(dict(reuniao))
    return resultado


def filtrar_coroinhas_busca(
    coroinhas: Sequence[Mapping[str, Any]], busca: str = ""
) -> list[dict[str, Any]]:
    """Filtra coroinhas por parte do nome (sem acento e sem caixa)."""
    termos = [t for t in _normalizar_texto(busca).split(" ") if t]
    if not termos:
        return [dict(c) for c in coroinhas]
    resultado: list[dict[str, Any]] = []
    for coroinha in coroinhas:
        nome = _normalizar_texto(coroinha.get("nome"))
        if all(termo in nome for termo in termos):
            resultado.append(dict(coroinha))
    return resultado


def dividir_ativos_inativos(
    coroinhas: Sequence[Mapping[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Separa os coroinhas em ativos e inativos, preservando a ordem."""
    ativos: list[dict[str, Any]] = []
    inativos: list[dict[str, Any]] = []
    for coroinha in coroinhas:
        if _esta_ativo(coroinha):
            ativos.append(dict(coroinha))
        else:
            inativos.append(dict(coroinha))
    return ativos, inativos


def painel_frequencia_reunioes(
    coroinhas: Sequence[Mapping[str, Any]],
    reunioes: Sequence[Mapping[str, Any]],
    presencas: Sequence[Mapping[str, Any]],
    meta_medalha: int = META_REUNIOES_MEDALHA,
) -> list[dict[str, Any]]:
    """Frequência de cada pessoa em reuniões/ensaios e progresso da medalha."""
    meta = max(1, _inteiro(meta_medalha) or META_REUNIOES_MEDALHA)
    ids_reunioes = {
        _inteiro(r.get("id")) for r in reunioes if r.get("id") is not None
    }
    total_reunioes = len(ids_reunioes)
    presencas_por_coroinha: dict[int, set[int]] = {}
    for p in presencas:
        if _inteiro(p.get("presente")) != 1:
            continue
        rid = _inteiro(p.get("reuniao_id"))
        if rid not in ids_reunioes:
            continue
        cid = _inteiro(p.get("coroinha_id"))
        if not cid:
            continue
        presencas_por_coroinha.setdefault(cid, set()).add(rid)

    itens: list[dict[str, Any]] = []
    for coroinha in coroinhas:
        cid = _inteiro(coroinha.get("id"))
        frequentou = len(presencas_por_coroinha.get(cid, set()))
        percentual = (
            round(frequentou / total_reunioes * 100, 1) if total_reunioes else 0.0
        )
        falta_medalha = max(0, meta - frequentou)
        itens.append(
            {
                "coroinha_id": cid,
                "nome": str(coroinha.get("nome") or f"Coroinha {cid}"),
                "foto_path": coroinha.get("foto_path"),
                "ativo": _esta_ativo(coroinha),
                "frequentou": frequentou,
                "total_reunioes": total_reunioes,
                "faltou": max(0, total_reunioes - frequentou),
                "percentual": percentual,
                "falta_para_medalha": falta_medalha,
                "medalha_conquistada": frequentou >= meta,
            }
        )
    itens.sort(
        key=lambda item: (
            0 if item["ativo"] else 1,
            -item["frequentou"],
            _normalizar_texto(item["nome"]),
            item["coroinha_id"],
        )
    )
    return itens
