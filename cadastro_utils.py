# -*- coding: utf-8 -*-
"""Funções puras da aba Cadastro de Coroinhas.

Concentra filtros, ordenação, pendências de cadastro e o resumo usado na ficha
do coroinha. Opera sobre as listas de dicionários devolvidas pelo backend
(``database.py`` / ``supabase_backend.py``), sem depender de Streamlit.
"""

from __future__ import annotations

import unicodedata
from datetime import date, datetime
from typing import Any, Mapping, Sequence

FILTRO_TODOS = "Todos"
FILTRO_NOVATOS = "🆕 Novatos (< 6 meses)"
FILTRO_VETERANOS = "🎖️ Veteranos (3+ anos)"
FILTRO_CERIMONIARIOS = "🕯️ Cerimoniários"
FILTRO_COORDENADORES = "👔 Coordenadores"
FILTRO_PENDENTES = "⚠️ Com pendências"
FILTRO_ANIVERSARIANTES = "🎂 Aniversariantes do mês"
FILTROS_TEMPO_PASTORAL: tuple[str, ...] = (
    FILTRO_TODOS,
    FILTRO_NOVATOS,
    FILTRO_VETERANOS,
    FILTRO_CERIMONIARIOS,
    FILTRO_COORDENADORES,
    FILTRO_PENDENTES,
    FILTRO_ANIVERSARIANTES,
)

STATUS_TODOS = "Todos"
STATUS_ATIVOS = "Ativos"
STATUS_INATIVOS = "Inativos"
OPCOES_STATUS: tuple[str, ...] = (STATUS_TODOS, STATUS_ATIVOS, STATUS_INATIVOS)

NIVEL_TODOS = "Todos"
OPCOES_NIVEL: tuple[str, ...] = (
    NIVEL_TODOS,
    "Iniciante",
    "Intermediário",
    "Experiente",
)

DISPONIBILIDADE_TODOS = "Todos"
DISPONIBILIDADE_TODOS_OS_DIAS = "Todos os dias"
OPCOES_DISPONIBILIDADE: tuple[str, ...] = (
    DISPONIBILIDADE_TODOS,
    DISPONIBILIDADE_TODOS_OS_DIAS,
    "Apenas Domingos",
    "Apenas Sábados",
)

ORDENAR_NOME = "Nome (A–Z)"
ORDENAR_ANIVERSARIO = "Aniversário (próximos)"
ORDENAR_RECENTES = "Mais recentes"
ORDENAR_TEMPO_PASTORAL = "Maior tempo de pastoral"
OPCOES_ORDENACAO: tuple[str, ...] = (
    ORDENAR_NOME,
    ORDENAR_ANIVERSARIO,
    ORDENAR_RECENTES,
    ORDENAR_TEMPO_PASTORAL,
)

PENDENCIAS_LABELS: tuple[str, ...] = (
    "Sem telefone dos pais",
    "Sem foto",
    "Sem data de nascimento",
    "Sem data de ingresso",
    "Sem nome do pai",
    "Sem nome da mãe",
)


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
    valor = coroinha.get("ativo", 1)
    if isinstance(valor, str):
        return _normalizar_texto(valor) in ("1", "true", "sim", "ativo")
    return bool(valor)


def _parse_data(valor: Any) -> date | None:
    """Converte date/datetime/ISO/DD-MM-AAAA/AAAA em ``date`` (tolerante)."""
    if valor is None or valor == "":
        return None
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    texto = str(valor).strip()
    if not texto:
        return None
    formatos: tuple[tuple[str, int], ...] = (
        ("%Y-%m-%d", 10),
        ("%d/%m/%Y", 10),
        ("%d/%m/%y", 10),
    )
    if len(texto) == 4 and texto.isdigit():
        formatos = (("%Y", 4),)
    for formato, recorte in formatos:
        try:
            return datetime.strptime(texto[:recorte], formato).date()
        except ValueError:
            continue
    return None


def _meses_desde(inicio: date | None, hoje: date | None = None) -> tuple[int, int] | None:
    """Retorna (anos, meses) completos desde ``inicio``."""
    if inicio is None:
        return None
    referencia = hoje or date.today()
    anos = referencia.year - inicio.year
    meses = referencia.month - inicio.month
    if referencia.day < inicio.day:
        meses -= 1
    if meses < 0:
        anos -= 1
        meses += 12
    if anos < 0:
        return None
    return anos, meses


def _meses_totais_pastoral(
    data_ingresso: Any, hoje: date | None = None
) -> int | None:
    """Total de meses completos desde o ingresso (``None`` se não informado)."""
    inicio = _parse_data(data_ingresso)
    resultado = _meses_desde(inicio, hoje)
    if resultado is None:
        return None
    anos, meses = resultado
    return anos * 12 + meses


def _normalizar_nivel(valor: Any) -> str:
    chave = _normalizar_texto(valor)
    if chave == "iniciante":
        return "Iniciante"
    if chave == "experiente":
        return "Experiente"
    return "Intermediário"


def _disponibilidade(coroinha: Mapping[str, Any]) -> str:
    chave = _normalizar_texto(coroinha.get("restricoes_dias"))
    if not chave or "todos" in chave:
        return DISPONIBILIDADE_TODOS_OS_DIAS
    domingo = "domingo" in chave
    sabado = "sabado" in chave
    if domingo and not sabado:
        return "Apenas Domingos"
    if sabado and not domingo:
        return "Apenas Sábados"
    return DISPONIBILIDADE_TODOS_OS_DIAS


def _esta_cerimoniario(coroinha: Mapping[str, Any]) -> bool:
    chave = _normalizar_texto(coroinha.get("cargo"))
    return "cerimoniario" in chave or "cerimoniaria" in chave


def _esta_coordenador(coroinha: Mapping[str, Any]) -> bool:
    return _normalizar_texto(coroinha.get("cargo")).startswith("coordenador")


def _coroinha_para_busca(coroinha: Mapping[str, Any]) -> str:
    """Texto normalizado (sem acentos e minúsculo) para a busca de coroinhas."""
    telefone = str(coroinha.get("telefone_pais") or "")
    digitos = "".join(ch for ch in telefone if ch.isdigit())
    partes = [
        coroinha.get("nome"),
        coroinha.get("nome_pai"),
        coroinha.get("nome_mae"),
        telefone,
        digitos,
    ]
    return _normalizar_texto(" ".join(str(p or "") for p in partes))


def pendencias_coroinha(coroinha: Mapping[str, Any]) -> list[str]:
    """Lista os campos importantes que estão faltando no cadastro."""
    pendencias: list[str] = []
    if not str(coroinha.get("telefone_pais") or "").strip():
        pendencias.append("Sem telefone dos pais")
    if not str(coroinha.get("foto_path") or "").strip():
        pendencias.append("Sem foto")
    if _parse_data(coroinha.get("data_nascimento")) is None:
        pendencias.append("Sem data de nascimento")
    if _parse_data(coroinha.get("data_ingresso")) is None:
        pendencias.append("Sem data de ingresso")
    if not str(coroinha.get("nome_pai") or "").strip():
        pendencias.append("Sem nome do pai")
    if not str(coroinha.get("nome_mae") or "").strip():
        pendencias.append("Sem nome da mãe")
    return pendencias


def resumo_pendencias(
    coroinhas: Sequence[Mapping[str, Any]],
) -> dict[str, int]:
    """Conta quantos cadastros têm cada tipo de pendência."""
    contagem = {label: 0 for label in PENDENCIAS_LABELS}
    for coroinha in coroinhas:
        for pendencia in pendencias_coroinha(coroinha):
            contagem[pendencia] = contagem.get(pendencia, 0) + 1
    return contagem


def filtrar_coroinhas(
    coroinhas: Sequence[Mapping[str, Any]],
    busca: str = "",
    filtro_rapido: str = FILTRO_TODOS,
    status: str = STATUS_TODOS,
    nivel: str = NIVEL_TODOS,
    disponibilidade: str = DISPONIBILIDADE_TODOS,
    hoje: date | None = None,
) -> list[dict[str, Any]]:
    """Filtra por busca, tempo/cargo, status, nível e disponibilidade."""
    referencia = hoje or date.today()
    partes_busca = [p for p in _normalizar_texto(busca).split(" ") if p]
    resultado: list[dict[str, Any]] = []
    for coroinha in coroinhas:
        if partes_busca and not all(
            parte in _coroinha_para_busca(coroinha) for parte in partes_busca
        ):
            continue

        if filtro_rapido == FILTRO_NOVATOS:
            meses = _meses_totais_pastoral(coroinha.get("data_ingresso"), referencia)
            if meses is None or meses >= 6:
                continue
        elif filtro_rapido == FILTRO_VETERANOS:
            meses = _meses_totais_pastoral(coroinha.get("data_ingresso"), referencia)
            if meses is None or meses < 36:
                continue
        elif filtro_rapido == FILTRO_CERIMONIARIOS:
            if not _esta_cerimoniario(coroinha):
                continue
        elif filtro_rapido == FILTRO_COORDENADORES:
            if not _esta_coordenador(coroinha):
                continue
        elif filtro_rapido == FILTRO_PENDENTES:
            if not pendencias_coroinha(coroinha):
                continue
        elif filtro_rapido == FILTRO_ANIVERSARIANTES:
            nascimento = _parse_data(coroinha.get("data_nascimento"))
            if nascimento is None or nascimento.month != referencia.month:
                continue

        if status == STATUS_ATIVOS and not _esta_ativo(coroinha):
            continue
        if status == STATUS_INATIVOS and _esta_ativo(coroinha):
            continue

        if nivel != NIVEL_TODOS:
            if _normalizar_nivel(coroinha.get("nivel_experiencia")) != _normalizar_nivel(
                nivel
            ):
                continue

        if (
            disponibilidade != DISPONIBILIDADE_TODOS
            and _disponibilidade(coroinha) != disponibilidade
        ):
            continue

        resultado.append(coroinha)
    return resultado


def proximo_aniversario(
    data_nascimento: Any, hoje: date | None = None
) -> tuple[date, int] | None:
    """Devolve ``(data_do_próximo_aniversário, dias_restantes)``."""
    nascimento = _parse_data(data_nascimento)
    if nascimento is None:
        return None
    referencia = hoje or date.today()
    for ano in (referencia.year, referencia.year + 1):
        try:
            proximo = date(ano, nascimento.month, nascimento.day)
        except ValueError:
            # 29/02 em ano não bissexto: usa 28/02 como referência.
            proximo = date(ano, 2, 28)
        if proximo >= referencia:
            return proximo, (proximo - referencia).days
    return None


def _dias_ate_aniversario(
    data_nascimento: Any, hoje: date | None = None
) -> int | None:
    resultado = proximo_aniversario(data_nascimento, hoje)
    return resultado[1] if resultado is not None else None


def ordenar_coroinhas(
    coroinhas: Sequence[Mapping[str, Any]],
    ordenacao: str = ORDENAR_NOME,
    hoje: date | None = None,
) -> list[dict[str, Any]]:
    """Ordena a lista de coroinhas conforme a opção escolhida."""
    referencia = hoje or date.today()

    def chave_nome(coroinha: Mapping[str, Any]) -> tuple[str, int]:
        return (_normalizar_texto(coroinha.get("nome")), _inteiro(coroinha.get("id")))

    if ordenacao == ORDENAR_ANIVERSARIO:
        def chave(coroinha: Mapping[str, Any]) -> tuple[int, int, str, int]:
            dias = _dias_ate_aniversario(coroinha.get("data_nascimento"), referencia)
            nome, cid = chave_nome(coroinha)
            if dias is None:
                return (1, 0, nome, cid)
            return (0, dias, nome, cid)

        return sorted(coroinhas, key=chave)

    if ordenacao == ORDENAR_RECENTES:
        def chave_recentes(coroinha: Mapping[str, Any]) -> tuple[int, str, int]:
            nome, cid = chave_nome(coroinha)
            return (-cid, nome, cid)

        return sorted(coroinhas, key=chave_recentes)

    if ordenacao == ORDENAR_TEMPO_PASTORAL:
        def chave_tempo(coroinha: Mapping[str, Any]) -> tuple[int, int, str, int]:
            data_ingresso = _parse_data(coroinha.get("data_ingresso"))
            nome, cid = chave_nome(coroinha)
            if data_ingresso is None:
                return (1, 0, nome, cid)
            return (0, data_ingresso.toordinal(), nome, cid)

        return sorted(coroinhas, key=chave_tempo)

    return sorted(coroinhas, key=chave_nome)


def _estatisticas_participacoes(
    participacoes: Sequence[Mapping[str, Any]],
) -> dict[str, int]:
    """Conta missas presentes/substituições/faltas (uma vez por escala)."""
    por_escala: dict[Any, dict[str, bool]] = {}
    for posicao, p in enumerate(participacoes):
        chave = p.get("escala_id")
        if chave is None:
            chave = p.get("id", f"linha-{posicao}")
        flags = por_escala.setdefault(
            chave, {"Presente": False, "Substituido": False, "Faltou": False}
        )
        status = str(p.get("status") or "Presente")
        if status in flags:
            flags[status] = True
        elif status.casefold() == "substituído":
            flags["Substituido"] = True
    presentes = sum(1 for flags in por_escala.values() if flags["Presente"])
    substituicoes = sum(
        1
        for flags in por_escala.values()
        if not flags["Presente"] and flags["Substituido"]
    )
    faltas = sum(
        1
        for flags in por_escala.values()
        if not flags["Presente"] and not flags["Substituido"] and flags["Faltou"]
    )
    return {
        "presentes": presentes,
        "substituicoes": substituicoes,
        "faltas": faltas,
    }


def _valor_ou(base: Mapping[str, Any], chave: str, padrao: Any) -> Any:
    valor = base.get(chave)
    return padrao if valor is None else valor


def resumo_ficha(
    coroinha: Mapping[str, Any],
    ranking_item: Mapping[str, Any] | None = None,
    participacoes: Sequence[Mapping[str, Any]] = (),
    reunioes: Sequence[Mapping[str, Any]] = (),
    presencas_reunioes: Sequence[Mapping[str, Any]] = (),
    hoje: date | None = None,
) -> dict[str, Any]:
    """Monta o resumo completo exibido na ficha do coroinha.

    As estatísticas consideram apenas o que já aconteceu até ``hoje`` (missas
    com data até a referência e reuniões até a referência e após o ingresso),
    separando a próxima missa futura como destaque.
    """
    referencia = hoje or date.today()
    cid = _inteiro(coroinha.get("id"))
    minhas = [
        p for p in participacoes if _inteiro(p.get("coroinha_id")) == cid
    ]
    base = ranking_item if isinstance(ranking_item, Mapping) else {}

    passadas: list[tuple[date, int, Mapping[str, Any]]] = []
    futuras: list[tuple[date, int, Mapping[str, Any]]] = []
    passadas_para_estatistica: list[Mapping[str, Any]] = []
    for indice, p in enumerate(minhas):
        data_missa = _parse_data(p.get("data_missa"))
        if data_missa is None:
            passadas_para_estatistica.append(p)
            continue
        registro = (data_missa, _inteiro(p.get("id")) or indice, p)
        if data_missa <= referencia:
            passadas.append(registro)
            passadas_para_estatistica.append(p)
        else:
            futuras.append(registro)

    estatisticas = _estatisticas_participacoes(passadas_para_estatistica)
    presentes = estatisticas["presentes"]
    substituicoes = estatisticas["substituicoes"]
    faltas = estatisticas["faltas"]
    serviu = presentes + substituicoes
    total_registros = serviu + faltas
    taxa_presenca = (
        round(serviu / total_registros * 100, 1) if total_registros else 0.0
    )

    data_ingresso = _parse_data(coroinha.get("data_ingresso"))
    mapa_reunioes: dict[int, Mapping[str, Any]] = {}
    for reuniao in reunioes:
        rid = _inteiro(reuniao.get("id"))
        if not rid or rid in mapa_reunioes:
            continue
        data_reuniao = _parse_data(reuniao.get("data_reuniao"))
        if data_reuniao is None or data_reuniao > referencia:
            continue
        if data_ingresso is not None and data_reuniao < data_ingresso:
            continue
        mapa_reunioes[rid] = reuniao
    total_reunioes = len(mapa_reunioes)
    presencas_pessoa = [
        p
        for p in presencas_reunioes
        if _inteiro(p.get("coroinha_id")) == cid and _inteiro(p.get("presente")) == 1
    ]
    reunioes_presentes = len(
        {
            _inteiro(p.get("reuniao_id"))
            for p in presencas_pessoa
            if _inteiro(p.get("reuniao_id")) in mapa_reunioes
        }
    )
    if not presencas_reunioes and base.get("reunioes_presentes") is not None:
        reunioes_presentes = min(
            int(_valor_ou(base, "reunioes_presentes", 0)), total_reunioes
        )
    taxa_reunioes = (
        round(reunioes_presentes / total_reunioes * 100, 1)
        if total_reunioes
        else 0.0
    )

    def _missa(registro: tuple[date, int, Mapping[str, Any]]) -> dict[str, Any]:
        data_missa, _, p = registro
        return {
            "data": data_missa.isoformat(),
            "status": str(p.get("status") or "Presente"),
            "capela": str(p.get("capela") or ""),
            "funcao": str(p.get("funcao") or ""),
        }

    ultima_missa = _missa(max(passadas, key=lambda r: (r[0], r[1]))) if passadas else None
    proxima_missa = _missa(min(futuras, key=lambda r: (r[0], r[1]))) if futuras else None

    ultima_reuniao: dict[str, Any] | None = None
    candidatas_reuniao: list[tuple[date, int, Mapping[str, Any]]] = []
    for p in presencas_pessoa:
        reuniao = mapa_reunioes.get(_inteiro(p.get("reuniao_id")))
        if not reuniao:
            continue
        data_reuniao = _parse_data(reuniao.get("data_reuniao"))
        if data_reuniao is None or data_reuniao > referencia:
            continue
        candidatas_reuniao.append(
            (data_reuniao, _inteiro(reuniao.get("id")), reuniao)
        )
    if candidatas_reuniao:
        data_reuniao, _, reuniao = max(
            candidatas_reuniao, key=lambda r: (r[0], r[1])
        )
        ultima_reuniao = {
            "data": data_reuniao.isoformat(),
            "tema": str(reuniao.get("tema") or ""),
        }

    aniversario = proximo_aniversario(coroinha.get("data_nascimento"), referencia)
    return {
        "presentes": presentes,
        "substituicoes": substituicoes,
        "faltas": faltas,
        "serviu": serviu,
        "taxa_presenca": round(float(taxa_presenca), 1),
        "pontos_quiz": int(
            _valor_ou(base, "pontos_quiz", coroinha.get("pontos_quiz") or 0)
        ),
        "reunioes_presentes": reunioes_presentes,
        "total_reunioes": total_reunioes,
        "taxa_reunioes": taxa_reunioes,
        "medalhas": list(base.get("medalhas") or []),
        "proxima_medalha": base.get("proxima_medalha"),
        "ultima_missa": ultima_missa,
        "proxima_missa": proxima_missa,
        "ultima_reuniao": ultima_reuniao,
        "proximo_aniversario": (
            {"data": aniversario[0].isoformat(), "dias": aniversario[1]}
            if aniversario is not None
            else None
        ),
    }
