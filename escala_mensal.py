# -*- coding: utf-8 -*-
"""Gerador de escala mensal e tabela em PDF (Mural / WhatsApp).

Módulo sem dependências de Streamlit ou do banco: recebe a lista de coroinhas
(no mesmo formato de ``database.listar_coroinhas``), a contagem histórica de
missas servidas (ranking), o mês/ano, os dias da semana escolhidos e devolve a
escala completa do mês.

Regras da geração automática
----------------------------
- considera apenas coroinhas ativos e disponíveis na data (restrições de dia
  da semana e ``indisponivel_ate`` / férias);
- quem tem o cargo ``Cerimoniário(a)`` participa normalmente e tem prioridade
  máxima nas funções de liderança (``Cerimoniário``, ``Missal``/``Librífero``,
  ``Turíbulo``/``Turiferário`` e ``Portador da comunhão``);
- nunca coloca um Iniciante em função complexa (Librífero, Turiferário,
  Cerimoniário), nem sozinho;
- coloca os Iniciantes primeiro em Ceruferários (Entrada / Evangelho) e
  Ofertório, passando para as demais funções simples somente quando sobram
  Iniciantes;
- não repete a mesma pessoa em duas funções na mesma missa;
- rodízio anti-repetição: evita escalar quem já serviu no fim de semana
  anterior (e também no mesmo fim de semana), usando essas pessoas apenas
  quando não há outra opção disponível/qualificada;
- distribui as funções priorizando quem serviu menos vezes no histórico e no
  próprio mês;
- nas funções com vários coroinhas, ``Ceruferários (Entrada / Evangelho)``
  recebe 4 pessoas e ``Ofertório`` recebe 3 (as demais recebem 1).

Também gera a tabela mensal em PDF A4 paisagem, pronta para imprimir na
sacristia ou enviar no grupo do WhatsApp.
"""

from __future__ import annotations

import calendar
import io
import re
import unicodedata
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable, Mapping

from reportlab.lib.colors import Color, HexColor
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas as pdfcanvas

import card_generator as cg
import escala_inteligente as ei
import escala_utils as eu

BASE_DIR = Path(__file__).resolve().parent
PASTA_FONTES = BASE_DIR / "fonts"

CAPELA_PADRAO = "Capela São Sebastião"
FUNCOES_MENSAIS: tuple[str, ...] = cg.FUNCOES_LITURGICAS
MESES: tuple[str, ...] = (
    "janeiro", "fevereiro", "março", "abril", "maio", "junho",
    "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
)
PLACEHOLDER_VAZIO = "—"
VAZIOS_CELULA = ("", "-", "–", "—", PLACEHOLDER_VAZIO)

TAMANHO_PAGINA = landscape(A4)  # 841,89 x 595,28 pt

# Cores padrão do PDF (identidade litúrgica bordô & dourado).
COR_PRINCIPAL_PADRAO = "#7f1d1d"
COR_ESCURA_PADRAO = "#450a0a"
COR_DESTAQUE_PADRAO = "#f59e0b"
COR_FUNDO_PADRAO = "#faf8f5"
COR_CLARA_PADRAO = "#fef3c7"
TEXTO_PADRAO = "#2b211b"
CINZA_PADRAO = "#6f6258"


# ---------------------------------------------------------------------------
# Datas e dias da semana
# ---------------------------------------------------------------------------

def _sem_acento(texto: Any) -> str:
    base = unicodedata.normalize("NFKD", str(texto or ""))
    return "".join(c for c in base if not unicodedata.combining(c)).casefold().strip()


_ALIASES_DIAS: dict[str, int] = {
    "segunda": 0,
    "segunda-feira": 0,
    "segundas": 0,
    "segundas-feiras": 0,
    "terca": 1,
    "terca-feira": 1,
    "tercas": 1,
    "tercas-feiras": 1,
    "quarta": 2,
    "quarta-feira": 2,
    "quartas": 2,
    "quartas-feiras": 2,
    "quinta": 3,
    "quinta-feira": 3,
    "quintas": 3,
    "quintas-feiras": 3,
    "sexta": 4,
    "sexta-feira": 4,
    "sextas": 4,
    "sextas-feiras": 4,
    "sabado": 5,
    "sabados": 5,
    "domingo": 6,
    "domingos": 6,
}


def normalizar_dias_semana(dias: Iterable[int | str] | int | str) -> list[int]:
    """Converte dias da semana (nomes ou números 0=segunda..6=domingo) em índices.

    Aceita ``"Domingo"``, ``"Domingos"``, ``"Sábados e Domingos"``,
    ``"Todos os dias"``, ``0``..``6`` etc. Devolve a lista ordenada e sem
    repetições. Levanta ``ValueError`` se nenhum dia válido for informado.
    """
    if dias is None:
        raise ValueError("Escolha pelo menos um dia da semana para as missas.")
    if isinstance(dias, (str, int)):
        dias = [dias]

    resultado: set[int] = set()
    for item in dias:
        if isinstance(item, bool):
            raise ValueError(f"Dia da semana inválido: {item!r}.")
        if isinstance(item, int):
            if 0 <= item <= 6:
                resultado.add(item)
                continue
            raise ValueError(f"Dia da semana inválido: {item!r}.")
        chave = _sem_acento(item)
        if not chave:
            continue
        if "todos" in chave:
            resultado.update(range(7))
            continue
        fragmentos = [
            parte.strip()
            for parte in re.split(r",|/|\be\b", chave)
            if parte.strip()
        ]
        if not fragmentos:
            fragmentos = [chave]
        for fragmento in fragmentos:
            if fragmento in _ALIASES_DIAS:
                resultado.add(_ALIASES_DIAS[fragmento])
            else:
                raise ValueError(f"Dia da semana inválido: {item!r}.")

    if not resultado:
        raise ValueError("Escolha pelo menos um dia da semana para as missas.")
    return sorted(resultado)


def _validar_mes_ano(ano: Any, mes: Any) -> tuple[int, int]:
    try:
        ano_int = int(ano)
        mes_int = int(mes)
    except (TypeError, ValueError) as exc:
        raise ValueError("Mês ou ano inválido.") from exc
    if not 1 <= mes_int <= 12:
        raise ValueError("Mês inválido: use um número de 1 a 12.")
    if not 1900 <= ano_int <= 2999:
        raise ValueError("Ano inválido.")
    return ano_int, mes_int


def ultimo_dia_do_mes(ano: Any, mes: Any) -> date:
    """Devolve o último dia do mês informado."""
    ano_int, mes_int = _validar_mes_ano(ano, mes)
    return date(ano_int, mes_int, calendar.monthrange(ano_int, mes_int)[1])


def datas_do_mes(ano: Any, mes: Any, dias_semana: Iterable[int | str]) -> list[date]:
    """Lista, em ordem, todas as datas do mês nos dias da semana escolhidos."""
    ano_int, mes_int = _validar_mes_ano(ano, mes)
    dias = set(normalizar_dias_semana(dias_semana))
    total_dias = calendar.monthrange(ano_int, mes_int)[1]
    datas = [
        date(ano_int, mes_int, dia)
        for dia in range(1, total_dias + 1)
        if date(ano_int, mes_int, dia).weekday() in dias
    ]
    if not datas:
        raise ValueError(
            "Nenhuma data encontrada no mês para os dias da semana escolhidos."
        )
    return datas


def chave_semana(data_missa: Any) -> date:
    """Devolve o domingo que fecha a semana da data (sábado e domingo juntos).

    Datas de sábado e domingo do mesmo fim de semana recebem a mesma chave; o
    fim de semana seguinte fica exatamente 7 dias depois.
    """
    data = _parse_data(data_missa)
    if data is None:
        raise ValueError("Data inválida para calcular a semana.")
    return data + timedelta(days=(6 - data.weekday()) % 7)


def _parse_data(valor: Any) -> date | None:
    if valor is None:
        return None
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    texto = str(valor).strip()
    if not texto:
        return None
    for formato, recorte in (
        ("%Y-%m-%d", 10),
        ("%d/%m/%Y", 10),
        ("%Y-%m-%d %H:%M:%S", 19),
    ):
        try:
            return datetime.strptime(texto[:recorte], formato).date()
        except ValueError:
            continue
    return None


def parse_data(valor: Any) -> date | None:
    """Converte ``date``, ``datetime`` ou texto ISO/``dd/mm/aaaa`` em ``date``."""
    return _parse_data(valor)


# ---------------------------------------------------------------------------
# Geração da escala do mês
# ---------------------------------------------------------------------------

def _contagem_servidas(ranking_serviu: Mapping[Any, Any] | None) -> dict[int, int]:
    contagem: dict[int, int] = {}
    for chave, valor in (ranking_serviu or {}).items():
        try:
            contagem[int(chave)] = int(valor or 0)
        except (TypeError, ValueError):
            continue
    return contagem


def gerar_escala_mensal(
    coroinhas: Iterable[Mapping[str, Any]],
    ranking_serviu: Mapping[Any, Any] | None,
    ano: Any,
    mes: Any,
    dias_semana: Iterable[int | str],
    funcoes: Iterable[str] | None = None,
    *,
    excecoes: Iterable[Mapping[str, Any]] | Mapping[Any, Any] | None = None,
    horario_padrao: Any = "",
    funcoes_solene: Iterable[str] | None = None,
    servidas_recentes: Mapping[Any, Any] | None = None,
    funcoes_servidas: Mapping[Any, Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    """Gera a escala de todas as missas do mês.

    Retorna um dicionário com::

        {
            "ano": 2026,
            "mes": 1,
            "datas": [date(...), ...],
            "funcoes": ["Procissão", ...],
            "linhas": [
                {
                    "data": date(2026, 1, 4),
                    "dia_semana": "Domingo",
                    "horario": "10:00",
                    "observacoes": "",
                    "tipo_celebracao": "Missa Comum",
                    "funcoes": {"Procissão": "Ana", ...},  # "" = sem coroinha
                },
                ...
            ],
            "avisos": ["04/01: Librífero sem coroinha ...", ...],
        }

    ``excecoes`` permite escolher datas específicas do mês como Missa Solene
    (15 funções), Sem missa, Celebração extra ou com horário/observação
    diferente. ``servidas_recentes`` e ``funcoes_servidas`` (opcionais) vêm de
    ``escala_utils.resumir_historico_recente`` e deixam o rodízio mais justo
    por período recente e por função específica.
    """
    ano_int, mes_int = _validar_mes_ano(ano, mes)
    lista_funcoes = list(funcoes) if funcoes is not None else list(FUNCOES_MENSAIS)
    if not lista_funcoes:
        raise ValueError("Informe ao menos uma função para a escala.")
    excecoes_norm = (
        eu.normalizar_excecoes_mes(excecoes, ano_int, mes_int)
        if excecoes
        else {}
    )
    datas_base = datas_do_mes(ano_int, mes_int, dias_semana)
    datas = [
        data
        for data in datas_base
        if (excecoes_norm.get(data) or {}).get("tipo") != eu.TIPO_EXCECAO_SEM_MISSA
    ]
    for data_exc, definicao in excecoes_norm.items():
        if definicao["tipo"] == eu.TIPO_EXCECAO_SEM_MISSA:
            continue
        if data_exc not in datas:
            datas.append(data_exc)
    datas = sorted(set(datas))
    if not datas:
        raise ValueError("Nenhuma data de missa restou após as exceções do mês.")

    funcoes_solene_list = (
        list(funcoes_solene)
        if funcoes_solene is not None
        else list(cg.FUNCOES_MISSA_SOLENE)
    )
    if not funcoes_solene_list:
        raise ValueError("Informe ao menos uma função para a Missa Solene.")
    tem_solene = any(
        (excecoes_norm.get(data) or {}).get("tipo") == eu.TIPO_EXCECAO_SOLENE
        for data in datas
    )
    funcoes_mes = list(lista_funcoes)
    if tem_solene:
        for funcao_extra in funcoes_solene_list:
            if funcao_extra not in funcoes_mes:
                funcoes_mes.append(funcao_extra)
    horario_base = eu.normalizar_horario(horario_padrao, estrito=True)

    todos = [dict(c) for c in coroinhas if c.get("id") is not None]
    ativos = [c for c in todos if bool(c.get("ativo", 1))]
    historico = _contagem_servidas(ranking_serviu)
    recentes: dict[int, int] = {}
    if servidas_recentes:
        for chave, valor in servidas_recentes.items():
            try:
                recentes[int(chave)] = int(valor or 0)
            except (TypeError, ValueError):
                continue
    funcoes_hist: dict[int, dict[str, int]] = {}
    if funcoes_servidas:
        for chave, mapa in funcoes_servidas.items():
            try:
                cid_hist = int(chave)
            except (TypeError, ValueError):
                continue
            if not isinstance(mapa, Mapping):
                continue
            contagens: dict[str, int] = {}
            for funcao_hist, qtd in mapa.items():
                try:
                    contagens[ei._chave_funcao(funcao_hist)] = int(qtd or 0)
                except (TypeError, ValueError):
                    continue
            funcoes_hist[cid_hist] = contagens

    contagem_mes: dict[int, int] = {}
    semanas: dict[date, set[int]] = {}
    linhas: list[dict[str, Any]] = []
    avisos: list[str] = []

    for data in datas:
        excecao = excecoes_norm.get(data) or {}
        tipo_excecao = excecao.get("tipo") or eu.TIPO_EXCECAO_COMUM
        if tipo_excecao == eu.TIPO_EXCECAO_SOLENE:
            funcoes_data_lista = funcoes_solene_list
            tipo_linha = eu.TIPOS_CELEBRACAO_LINHA[eu.TIPO_EXCECAO_SOLENE]
        elif tipo_excecao == eu.TIPO_EXCECAO_EXTRA:
            funcoes_data_lista = lista_funcoes
            tipo_linha = eu.TIPOS_CELEBRACAO_LINHA[eu.TIPO_EXCECAO_EXTRA]
        else:
            funcoes_data_lista = lista_funcoes
            tipo_linha = eu.TIPOS_CELEBRACAO_LINHA[eu.TIPO_EXCECAO_COMUM]
        horario_linha = excecao.get("horario") or horario_base
        observacoes_linha = excecao.get("observacoes") or ""

        dia_semana = cg.DIAS_SEMANA[data.weekday()]
        semana = chave_semana(data)
        anterior = semanas.get(semana - timedelta(days=7), set())
        atual = semanas.get(semana, set())
        disponiveis = [
            c for c in ativos if ei.coroinha_disponivel(c, data)
        ]
        usados: set[int] = set()
        funcoes_data: dict[str, str] = {funcao: "" for funcao in funcoes_data_lista}
        complexas = [f for f in funcoes_data_lista if ei.eh_funcao_complexa(f)]
        if any(ei.eh_cargo_cerimoniario(c) for c in ativos):
            complexas.sort(
                key=lambda funcao: 0
                if ei._chave_funcao(funcao) == "cerimoniario"
                else 1
            )
        funcoes_iniciantes = [
            f
            for f in funcoes_data_lista
            if not ei.eh_funcao_complexa(f) and ei.eh_funcao_para_iniciante(f)
        ]
        ordem_original = {
            funcao: indice for indice, funcao in enumerate(funcoes_data_lista)
        }
        outras_simples = sorted(
            (
                f
                for f in funcoes_data_lista
                if not ei.eh_funcao_complexa(f)
                and not ei.eh_funcao_para_iniciante(f)
            ),
            key=lambda funcao: (
                0 if ei.eh_funcao_lideranca(funcao) else 1,
                ordem_original[funcao],
            ),
        )
        prioritarias = {
            f for f in funcoes_data_lista if ei.eh_funcao_lideranca(f)
        }
        prioritarias_restantes = set(prioritarias)

        def escolher(funcao: str, preferir_iniciante: bool = False) -> str | None:
            complexa = ei.eh_funcao_complexa(funcao)
            priorizar_cerimoniario = ei.eh_funcao_lideranca(funcao)
            reservar_cerimoniarios = bool(
                prioritarias_restantes and funcao not in prioritarias_restantes
            )
            chave_funcao_atual = ei._chave_funcao(funcao)

            def montar_candidatos(
                somente_iniciante: bool,
            ) -> list[tuple[tuple[int, int, int, int, int, str, int], Mapping[str, Any], int]]:
                lista: list[
                    tuple[tuple[int, int, int, int, int, str, int], Mapping[str, Any], int]
                ] = []
                for coroinha in disponiveis:
                    try:
                        cid = int(coroinha["id"])
                    except (KeyError, TypeError, ValueError):
                        continue
                    if cid in usados:
                        continue
                    cerimoniario = ei.eh_cargo_cerimoniario(coroinha)
                    if reservar_cerimoniarios and cerimoniario:
                        continue
                    nivel = ei.normalizar_nivel(coroinha.get("nivel_experiencia"))
                    if (
                        complexa
                        and nivel == ei.NIVEL_INICIANTE
                        and not (priorizar_cerimoniario and cerimoniario)
                    ):
                        continue
                    if somente_iniciante and nivel != ei.NIVEL_INICIANTE:
                        continue
                    if cid in anterior:
                        prioridade = 2  # só se não houver mais ninguém
                    elif cid in atual:
                        prioridade = 1  # já serviu no mesmo fim de semana
                    else:
                        prioridade = 0
                    prioridade_cargo = (
                        0
                        if priorizar_cerimoniario and cerimoniario
                        else 1
                    )
                    total = historico.get(cid, 0) + contagem_mes.get(cid, 0)
                    total_funcao = funcoes_hist.get(cid, {}).get(chave_funcao_atual, 0)
                    chave = (
                        prioridade_cargo,
                        prioridade,
                        recentes.get(cid, 0),
                        total_funcao,
                        total,
                        str(coroinha.get("nome") or "").casefold(),
                        cid,
                    )
                    lista.append((chave, coroinha, cid))
                return lista

            candidatos = montar_candidatos(True) if preferir_iniciante else []
            if not candidatos:
                candidatos = montar_candidatos(False)
            if not candidatos:
                return None
            candidatos.sort(key=lambda item: item[0])
            _, coroinha, cid = candidatos[0]
            usados.add(cid)
            contagem_mes[cid] = contagem_mes.get(cid, 0) + 1
            return str(coroinha.get("nome") or f"ID {cid}")

        def preencher(funcao: str, preferir_iniciante: bool = False) -> None:
            nomes_funcao: list[str] = []
            for _ in range(ei.vagas_para_funcao(funcao)):
                nome = escolher(funcao, preferir_iniciante=preferir_iniciante)
                if nome is None:
                    break
                nomes_funcao.append(nome)
            if nomes_funcao:
                funcoes_data[funcao] = " / ".join(nomes_funcao)
            prioritarias_restantes.discard(funcao)

        # Reserva primeiro quem tem experiência (e os Cerimoniários para as
        # funções de liderança) nas funções complexas.
        for funcao in complexas:
            preencher(funcao)
        # Ceruferários e Ofertório são preenchidas antes das demais simples e
        # com prioridade para coroinhas Iniciantes.
        for funcao in funcoes_iniciantes:
            preencher(funcao, preferir_iniciante=True)
        for funcao in outras_simples:
            preencher(funcao)

        semanas[semana] = atual | usados

        if not disponiveis:
            avisos.append(
                f"{data:%d/%m}: nenhum coroinha ativo disponível — "
                f"{len(funcoes_data_lista)} função(ões) sem preenchimento."
            )
        else:
            for funcao in complexas + funcoes_iniciantes + outras_simples:
                if funcoes_data[funcao]:
                    continue
                if ei.eh_funcao_complexa(funcao):
                    avisos.append(
                        f"{data:%d/%m}: {funcao} sem coroinha disponível/qualificado(a) "
                        "(Iniciante não fica em função complexa)."
                    )
                else:
                    avisos.append(
                        f"{data:%d/%m}: {funcao} sem coroinha disponível."
                    )

        linhas.append(
            {
                "data": data,
                "dia_semana": dia_semana,
                "horario": horario_linha,
                "observacoes": observacoes_linha,
                "tipo_celebracao": tipo_linha,
                "funcoes": funcoes_data,
            }
        )

    return {
        "ano": ano_int,
        "mes": mes_int,
        "datas": datas,
        "funcoes": funcoes_mes,
        "linhas": linhas,
        "avisos": avisos,
    }


def _nome_limpo(valor: Any) -> str:
    if valor is None:
        return ""
    if isinstance(valor, float) and valor != valor:  # NaN vindo de tabela editada
        return ""
    texto = str(valor).strip()
    if texto in VAZIOS_CELULA:
        return ""
    return texto


def dividir_nomes_celula(valor: Any) -> list[str]:
    """Separa em lista os nomes de uma função (texto com `` / `` ou lista).

    Na tabela mensal as funções com vários coroinhas (Ceruferários e Ofertório)
    são exibidas como ``"Ana / Bia / Caio / Duda"``. Esta função devolve cada nome
    individual, ignorando placeholders vazios.
    """
    if valor is None:
        return []
    if isinstance(valor, (list, tuple, set)):
        itens: Iterable[Any] = (
            sorted(valor, key=str) if isinstance(valor, set) else valor
        )
    else:
        itens = [valor]
    nomes: list[str] = []
    for item in itens:
        if item is None:
            continue
        for parte in str(item).split("/"):
            nome = _nome_limpo(parte)
            if nome:
                nomes.append(nome)
    return nomes


def validar_escala_mensal(
    coroinhas: Iterable[Mapping[str, Any]],
    registros: Iterable[Mapping[str, Any]],
) -> list[str]:
    """Confere a escala (gerada ou editada) e lista alertas sem bloquear o uso.

    Verifica nomes desconhecidos, pessoa repetida na mesma missa, indisponível
    ou inativo, Iniciante em função complexa e repetição em fins de semana
    consecutivos.
    """
    cadastro: dict[str, Mapping[str, Any]] = {}
    for coroinha in coroinhas:
        nome = str(coroinha.get("nome") or "").strip()
        if nome:
            cadastro[nome.casefold()] = coroinha

    avisos: list[str] = []
    semanas_por_nome: dict[str, list[tuple[date, date]]] = {}
    dias_por_nome: dict[str, dict[date, int]] = {}
    nomes_exibicao: dict[str, str] = {}

    for registro in registros:
        data = _parse_data(registro.get("data") or registro.get("data_missa"))
        if data is None:
            continue
        funcoes = registro.get("funcoes") or {}
        vistos_na_missa: set[str] = set()
        for funcao, valor in funcoes.items():
            for nome in dividir_nomes_celula(valor):
                chave_nome = nome.casefold()
                coroinha = cadastro.get(chave_nome)
                if coroinha is None:
                    avisos.append(
                        f"{data:%d/%m}: “{nome}” não está cadastrado(a) (em {funcao})."
                    )
                    continue
                nomes_exibicao.setdefault(chave_nome, str(coroinha.get("nome") or nome))
                if chave_nome in vistos_na_missa:
                    avisos.append(
                        f"{data:%d/%m}: {nome} aparece em mais de uma função na mesma missa."
                    )
                else:
                    por_dia = dias_por_nome.setdefault(chave_nome, {})
                    por_dia[data] = por_dia.get(data, 0) + 1
                vistos_na_missa.add(chave_nome)

                if not bool(coroinha.get("ativo", 1)):
                    avisos.append(
                        f"{data:%d/%m}: {nome} está inativo(a) e foi escalado(a) em {funcao}."
                    )
                motivos = ei.motivos_indisponibilidade(coroinha, data)
                if motivos:
                    avisos.append(
                        f"{data:%d/%m}: {nome} está indisponível ({' / '.join(motivos)}) "
                        f"em {funcao}."
                    )
                nivel = ei.normalizar_nivel(coroinha.get("nivel_experiencia"))
                funcao_exibicao = cg.nome_funcao_exibicao(funcao)
                if (
                    ei.eh_funcao_complexa(funcao_exibicao)
                    and nivel == ei.NIVEL_INICIANTE
                ):
                    avisos.append(
                        f"{data:%d/%m}: {nome} é Iniciante em {funcao_exibicao}, "
                        "uma função complexa."
                    )
                semanas_por_nome.setdefault(chave_nome, []).append(
                    (data, chave_semana(data))
                )

    for chave_nome, contagem_dias in dias_por_nome.items():
        nome = nomes_exibicao.get(chave_nome, chave_nome)
        for data_duplicada, quantidade in sorted(contagem_dias.items()):
            if quantidade > 1:
                avisos.append(
                    f"{nome} está escalado(a) em {quantidade} missas no mesmo dia "
                    f"({data_duplicada:%d/%m})."
                )

    for chave_nome, ocorrencias in semanas_por_nome.items():
        por_semana: dict[date, date] = {}
        for data, semana in sorted(ocorrencias, key=lambda item: item[0]):
            por_semana.setdefault(semana, data)
        semanas_ordenadas = sorted(por_semana.keys())
        for anterior, seguinte in zip(semanas_ordenadas, semanas_ordenadas[1:]):
            if (seguinte - anterior).days == 7:
                nome = nomes_exibicao.get(chave_nome, chave_nome)
                avisos.append(
                    f"{nome} está escalado(a) em fins de semana consecutivos "
                    f"({por_semana[anterior]:%d/%m} e {por_semana[seguinte]:%d/%m})."
                )

    # Remove alertas repetidos mantendo a ordem.
    vistos: set[str] = set()
    unicos: list[str] = []
    for aviso in avisos:
        if aviso not in vistos:
            vistos.add(aviso)
            unicos.append(aviso)
    return unicos


# ---------------------------------------------------------------------------
# PDF da tabela mensal
# ---------------------------------------------------------------------------

@lru_cache(maxsize=1)
def _fontes() -> dict[str, str]:
    """Registra as fontes DejaVu do projeto (com fallback para as do PDF)."""
    candidatos = {
        "regular": ("EscalaMensalRegular", "DejaVuSans.ttf", "Helvetica"),
        "negrito": ("EscalaMensalNegrito", "DejaVuSans-Bold.ttf", "Helvetica-Bold"),
        "titulo": ("EscalaMensalTitulo", "DejaVuSerif-Bold.ttf", "Times-Bold"),
    }
    mapa: dict[str, str] = {}
    registradas = set(pdfmetrics.getRegisteredFontNames())
    for tipo, (nome, arquivo, fallback) in candidatos.items():
        caminho = PASTA_FONTES / arquivo
        if caminho.is_file():
            try:
                if nome not in registradas:
                    pdfmetrics.registerFont(TTFont(nome, str(caminho)))
                mapa[tipo] = nome
                continue
            except Exception:
                pass
        mapa[tipo] = fallback
    return mapa


def _hex_color(valor: Any, padrao: str) -> Color:
    texto = str(valor or "").strip()
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", texto):
        texto = padrao
    try:
        return HexColor(texto)
    except Exception:
        return HexColor(padrao)


def _misturar(a: Color, b: Color, fator: float) -> Color:
    fator = max(0.0, min(1.0, float(fator)))
    return Color(
        a.red * (1.0 - fator) + b.red * fator,
        a.green * (1.0 - fator) + b.green * fator,
        a.blue * (1.0 - fator) + b.blue * fator,
    )


def _quebrar_linhas(
    texto: Any, fonte: str, tamanho: float, largura_max: float
) -> list[str]:
    palavras = str(texto or "").split()
    if not palavras:
        return [""]
    linhas: list[str] = []
    atual = ""
    for palavra in palavras:
        teste = palavra if not atual else f"{atual} {palavra}"
        if not atual or pdfmetrics.stringWidth(teste, fonte, tamanho) <= largura_max:
            atual = teste
        else:
            linhas.append(atual)
            atual = palavra
    if atual:
        linhas.append(atual)
    return linhas


def _linhas_celula(
    texto: Any,
    fonte: str,
    tamanho: float,
    largura_max: float,
    max_linhas: int = 4,
) -> list[str]:
    linhas = _quebrar_linhas(texto, fonte, tamanho, largura_max)
    if len(linhas) <= max_linhas:
        return linhas
    linhas = linhas[:max_linhas]
    ultima = linhas[-1]
    while ultima and pdfmetrics.stringWidth(ultima + "…", fonte, tamanho) > largura_max:
        ultima = ultima[:-1]
    linhas[-1] = (ultima.rstrip() + "…") if ultima else "…"
    return linhas


def _desenhar_texto_espacado(
    c: pdfcanvas.Canvas,
    texto: str,
    x: float,
    y: float,
    fonte: str,
    tamanho: float,
    cor: Color,
    espaco: float,
) -> None:
    c.setFont(fonte, tamanho)
    c.setFillColor(cor)
    for ch in texto:
        c.drawString(x, y, ch)
        x += pdfmetrics.stringWidth(ch, fonte, tamanho) + espaco


def _preparar_registros_pdf(
    linhas: Iterable[Mapping[str, Any]], funcoes: list[str]
) -> list[dict[str, Any]]:
    preparados: list[tuple[date, str, dict[str, list[str]], dict[str, str]]] = []
    todos_nomes: list[str] = []
    for item in linhas:
        data = _parse_data(item.get("data") or item.get("data_missa"))
        if data is None:
            raise ValueError("Data inválida na tabela mensal.")
        funcoes_item = item.get("funcoes")
        if not isinstance(funcoes_item, Mapping):
            funcoes_item = {funcao: item.get(funcao) for funcao in funcoes}
        nomes_por_funcao: dict[str, list[str]] = {}
        for funcao in funcoes:
            nomes = [
                " ".join(str(nome or "").split())
                for nome in dividir_nomes_celula(funcoes_item.get(funcao, ""))
            ]
            nomes_por_funcao[funcao] = nomes
            todos_nomes.extend(nomes)
        dia = str(item.get("dia_semana") or cg.DIAS_SEMANA[data.weekday()]).strip()
        extras = {
            "horario": eu.normalizar_horario(
                item.get("horario"), estrito=False
            ),
            "observacoes": str(item.get("observacoes") or "").strip()
            if str(item.get("observacoes") or "").strip().casefold()
            not in ("nan", "none", "nat", "<na>")
            else "",
            "tipo_celebracao": str(item.get("tipo_celebracao") or "").strip(),
        }
        preparados.append((data, dia, nomes_por_funcao, extras))
    if not preparados:
        raise ValueError("Nenhuma data para gerar o PDF da escala mensal.")
    # Abrevia consistentemente e diferencia nomes com a mesma abreviação
    # (ex.: duas pessoas chamadas "Ana Luiza").
    rotulos = cg._mapa_nomes_curto(todos_nomes)
    registros: list[dict[str, Any]] = []
    for data, dia, nomes_por_funcao, extras in preparados:
        valores: dict[str, str] = {}
        for funcao in funcoes:
            valores[funcao] = " / ".join(
                rotulos.get(nome.casefold(), cg.nome_curto_escala(nome))
                for nome in nomes_por_funcao[funcao]
            )
        registros.append(
            {
                "data": data,
                "dia_semana": dia,
                "horario": extras["horario"],
                "observacoes": extras["observacoes"],
                "tipo_celebracao": extras["tipo_celebracao"],
                "funcoes": valores,
            }
        )
    registros.sort(key=lambda registro: registro["data"])
    return registros


def nome_arquivo_pdf_mensal(ano: Any, mes: Any, capela: Any = CAPELA_PADRAO) -> str:
    """Nome de arquivo seguro para o PDF mensal."""
    try:
        ano_int, mes_int = _validar_mes_ano(ano, mes)
    except ValueError:
        hoje = date.today()
        ano_int, mes_int = hoje.year, hoje.month
    base = _sem_acento(capela or CAPELA_PADRAO)
    base = re.sub(r"[^a-z0-9]+", "_", base).strip("_")
    return f"escala_mensal_{ano_int}_{mes_int:02d}_{base[:36] or 'pastoral'}.pdf"


def _desenhar_cabecalho_principal(
    c: pdfcanvas.Canvas,
    largura: float,
    altura: float,
    capela: str,
    nome_mes: str,
    ano: int,
    total_celebracoes: int,
    total_funcoes: int,
    fontes: dict[str, str],
    cores: dict[str, Color],
) -> float:
    """Desenha o banner de título da primeira página e devolve a base dele."""
    margem = 22.0
    topo = altura - margem
    altura_banner = 80.0
    base = topo - altura_banner
    largura_banner = largura - 2 * margem

    c.saveState()
    c.setFillColor(cores["escura"])
    c.setStrokeColor(cores["destaque"])
    c.setLineWidth(1.2)
    c.roundRect(margem, base, largura_banner, altura_banner, 12, fill=1, stroke=1)
    # Faixa fina de destaque no rodapé do banner
    c.setFillColor(cores["destaque"])
    c.rect(margem + 12, base + 7, 46, 2.2, fill=1, stroke=0)

    x = margem + 20
    _desenhar_texto_espacado(
        c,
        "PASTORAL DOS COROINHAS",
        x,
        topo - 22,
        fontes["negrito"],
        7.8,
        cores["destaque"],
        1.7,
    )

    tam_titulo = 21.0
    while (
        tam_titulo > 12.0
        and pdfmetrics.stringWidth(capela, fontes["titulo"], tam_titulo)
        > largura_banner - 220
    ):
        tam_titulo -= 0.6
    c.setFont(fontes["titulo"], tam_titulo)
    c.setFillColor(cores["clara"])
    c.drawString(x, topo - 48, capela)

    c.setFont(fontes["regular"], 10.6)
    c.setFillColor(cores["clara"])
    c.drawString(x, topo - 66, f"Escala Mensal — {nome_mes} de {ano}")

    direita = largura - margem - 20
    texto_celebracoes = (
        f"{total_celebracoes} celebração"
        if total_celebracoes == 1
        else f"{total_celebracoes} celebrações"
    )
    c.setFont(fontes["negrito"], 10.2)
    c.setFillColor(cores["destaque"])
    c.drawRightString(direita, topo - 37, texto_celebracoes)
    c.setFont(fontes["regular"], 8.0)
    c.setFillColor(cores["clara"])
    c.drawRightString(direita, topo - 51, f"{total_funcoes} funções por missa")
    c.setFont(fontes["regular"], 7.2)
    c.drawRightString(direita, topo - 64, f"Gerado em {date.today():%d/%m/%Y}")
    c.restoreState()
    return base


def _desenhar_cabecalho_continuacao(
    c: pdfcanvas.Canvas,
    largura: float,
    altura: float,
    capela: str,
    nome_mes: str,
    ano: int,
    fontes: dict[str, str],
    cores: dict[str, Color],
) -> None:
    margem = 22.0
    y = altura - 30
    c.saveState()
    c.setFillColor(cores["principal"])
    c.setFont(fontes["titulo"], 12.0)
    c.drawString(margem, y, capela)
    c.setFillColor(cores["cinza"])
    c.setFont(fontes["regular"], 8.4)
    c.drawRightString(
        largura - margem,
        y,
        f"Escala Mensal — {nome_mes} de {ano} (continuação)",
    )
    c.setStrokeColor(cores["destaque"])
    c.setLineWidth(0.9)
    c.line(margem, y - 8, largura - margem, y - 8)
    c.restoreState()


def _desenhar_cabecalho_tabela(
    c: pdfcanvas.Canvas,
    y_topo: float,
    x0: float,
    larguras: list[float],
    linhas_cabecalho: list[list[str]],
    altura_cabecalho: float,
    fontes: dict[str, str],
    cores: dict[str, Color],
) -> None:
    largura_total = sum(larguras)
    c.saveState()
    c.setFillColor(cores["principal"])
    c.rect(x0, y_topo - altura_cabecalho, largura_total, altura_cabecalho, fill=1, stroke=0)

    separador = _misturar(cores["clara"], cores["principal"], 0.55)
    x = x0
    for indice, (largura_col, linhas) in enumerate(zip(larguras, linhas_cabecalho)):
        total_linhas = len(linhas)
        bloco = total_linhas * 8.0
        y_primeira = y_topo - (altura_cabecalho - bloco) / 2.0 - 6.6
        c.setFont(fontes["negrito"], 6.6)
        c.setFillColor(cores["clara"])
        for pos, linha in enumerate(linhas):
            c.drawCentredString(
                x + largura_col / 2.0,
                y_primeira - pos * 8.0,
                linha,
            )
        if indice > 0:
            c.setStrokeColor(separador)
            c.setLineWidth(0.4)
            c.line(
                x,
                y_topo - altura_cabecalho,
                x,
                y_topo,
            )
        x += largura_col

    c.setStrokeColor(cores["destaque"])
    c.setLineWidth(0.8)
    c.rect(
        x0,
        y_topo - altura_cabecalho,
        largura_total,
        altura_cabecalho,
        fill=0,
        stroke=1,
    )
    c.restoreState()


def gerar_pdf_mensal(
    linhas: Iterable[Mapping[str, Any]],
    ano: Any,
    mes: Any,
    capela: Any = CAPELA_PADRAO,
    funcoes: Iterable[str] | None = None,
    *,
    cor_principal: str = COR_PRINCIPAL_PADRAO,
    cor_escura: str = COR_ESCURA_PADRAO,
    cor_destaque: str = COR_DESTAQUE_PADRAO,
    cor_fundo: str = COR_FUNDO_PADRAO,
    cor_clara: str = COR_CLARA_PADRAO,
) -> bytes:
    """Gera a tabela mensal em PDF A4 paisagem e devolve os bytes.

    ``linhas`` pode conter ``{"data", "dia_semana", "funcoes"}`` (formato de
    ``gerar_escala_mensal`` / tabela editada). As cores padrão seguem a
    identidade bordô & dourado; o app pode passar as cores do tema escolhido.
    """
    ano_int, mes_int = _validar_mes_ano(ano, mes)
    lista_funcoes = list(funcoes) if funcoes is not None else list(FUNCOES_MENSAIS)
    if not lista_funcoes:
        raise ValueError("Informe ao menos uma função para o PDF mensal.")
    registros = _preparar_registros_pdf(linhas, lista_funcoes)
    capela_limpa = str(capela or CAPELA_PADRAO).strip() or CAPELA_PADRAO
    nome_mes = MESES[mes_int - 1].capitalize()

    fontes = _fontes()
    reg = fontes["regular"]
    neg = fontes["negrito"]
    tit = fontes["titulo"]

    principal = _hex_color(cor_principal, COR_PRINCIPAL_PADRAO)
    escura = _hex_color(cor_escura, COR_ESCURA_PADRAO)
    destaque = _hex_color(cor_destaque, COR_DESTAQUE_PADRAO)
    fundo = _hex_color(cor_fundo, COR_FUNDO_PADRAO)
    clara = _hex_color(cor_clara, COR_CLARA_PADRAO)
    branco = HexColor("#ffffff")
    texto = HexColor(TEXTO_PADRAO)
    cinza = HexColor(CINZA_PADRAO)
    cinza_claro = _misturar(cinza, branco, 0.55)
    grade = _misturar(principal, branco, 0.80)
    faixa_alternada = _misturar(principal, branco, 0.93)
    cores = {
        "principal": principal,
        "escura": escura,
        "destaque": destaque,
        "fundo": fundo,
        "clara": clara,
        "cinza": cinza,
    }

    largura, altura = TAMANHO_PAGINA
    margem_x = 22.0
    largura_util = largura - 2 * margem_x

    tem_horario = any(
        re.fullmatch(r"\d{2}:\d{2}", registro.get("horario") or "")
        for registro in registros
    )
    tem_obs = any(registro.get("observacoes") for registro in registros)
    col_data = 68.0 if tem_horario else 54.0
    col_obs = 92.0 if tem_obs else 0.0
    col_funcao = (largura_util - col_data - col_obs) / len(lista_funcoes)
    larguras = [col_data] + [col_funcao] * len(lista_funcoes)
    if tem_obs:
        larguras.append(col_obs)
    x0 = margem_x
    largura_tabela = sum(larguras)

    tam_cabecalho = 6.6
    # Com muitas funções (ex.: Missa Solene com 15 + Horário + Observações)
    # as colunas ficam estreitas: reduz a fonte do cabeçalho para as palavras
    # maiores não invadirem a coluna vizinha.
    for funcao in lista_funcoes:
        for palavra in str(funcao).split():
            largura_palavra = pdfmetrics.stringWidth(palavra, neg, 6.6)
            if largura_palavra > col_funcao - 4:
                tam_cabecalho = min(
                    tam_cabecalho,
                    max(4.2, 6.6 * (col_funcao - 4) / largura_palavra),
                )
    tam_corpo = 7.4
    linhas_cabecalho: list[list[str]] = [
        ["DATA", "DIA", "HORÁRIO"] if tem_horario else ["DATA", "DIA"]
    ]
    for funcao in lista_funcoes:
        linhas_cabecalho.append(
            _linhas_celula(funcao, neg, tam_cabecalho, col_funcao - 6, max_linhas=4)
        )
    if tem_obs:
        linhas_cabecalho.append(["OBSERVAÇÕES"])
    max_linhas_cabecalho = max(len(linhas) for linhas in linhas_cabecalho)
    altura_cabecalho = max(27.0, max_linhas_cabecalho * 8.0 + 10.0)

    # Pré-calcula as linhas de cada célula e a altura de cada registro.
    celulas_registros: list[dict[str, list[str]]] = []
    alturas_registros: list[float] = []
    for registro in registros:
        celulas: dict[str, list[str]] = {}
        max_linhas = 1
        for funcao in lista_funcoes:
            valor = registro["funcoes"].get(funcao) or PLACEHOLDER_VAZIO
            linhas_celula = _linhas_celula(
                valor, reg, tam_corpo, col_funcao - 6, max_linhas=8
            )
            celulas[funcao] = linhas_celula
            max_linhas = max(max_linhas, len(linhas_celula))
        if tem_obs:
            obs = registro.get("observacoes") or ""
            celulas["__obs__"] = (
                _linhas_celula(obs, reg, 5.9, col_obs - 6, max_linhas=4)
                if obs
                else [""]
            )
            max_linhas = max(max_linhas, len(celulas["__obs__"]))
        celulas_registros.append(celulas)
        alturas_registros.append(max(21.0, max_linhas * 8.8 + 8.0))

    margem_base = 34.0
    topo_tabela_p1 = altura - 22.0 - 80.0 - 14.0
    topo_tabela_cont = altura - 52.0
    capacidade_p1 = topo_tabela_p1 - margem_base
    capacidade_cont = topo_tabela_cont - margem_base

    paginas: list[list[int]] = [[]]
    usado = altura_cabecalho
    for indice, altura_registro in enumerate(alturas_registros):
        capacidade = capacidade_p1 if len(paginas) == 1 else capacidade_cont
        if usado + altura_registro > capacidade and paginas[-1]:
            paginas.append([])
            usado = altura_cabecalho
            capacidade = capacidade_cont
        paginas[-1].append(indice)
        usado += altura_registro

    total_paginas = len(paginas)
    buffer = io.BytesIO()
    c = pdfcanvas.Canvas(buffer, pagesize=TAMANHO_PAGINA)
    c.setTitle(f"Escala Mensal - {nome_mes} de {ano_int} - {capela_limpa}")
    c.setAuthor("Pastoral dos Coroinhas")
    c.setSubject("Tabela mensal de escala dos coroinhas")

    for numero_pagina, indices in enumerate(paginas, start=1):
        c.saveState()
        c.setFillColor(fundo)
        c.rect(0, 0, largura, altura, fill=1, stroke=0)

        if numero_pagina == 1:
            base_banner = _desenhar_cabecalho_principal(
                c,
                largura,
                altura,
                capela_limpa,
                nome_mes,
                ano_int,
                len(registros),
                len(lista_funcoes),
                fontes,
                cores,
            )
            y_topo = base_banner - 14.0
        else:
            _desenhar_cabecalho_continuacao(
                c,
                largura,
                altura,
                capela_limpa,
                nome_mes,
                ano_int,
                fontes,
                cores,
            )
            y_topo = topo_tabela_cont

        _desenhar_cabecalho_tabela(
            c,
            y_topo,
            x0,
            larguras,
            linhas_cabecalho,
            altura_cabecalho,
            fontes,
            cores,
        )
        y = y_topo - altura_cabecalho

        for indice in indices:
            registro = registros[indice]
            altura_registro = alturas_registros[indice]
            celulas = celulas_registros[indice]
            preenchimento = branco if indice % 2 == 0 else faixa_alternada
            c.setFillColor(preenchimento)
            c.rect(
                x0,
                y - altura_registro,
                largura_tabela,
                altura_registro,
                fill=1,
                stroke=0,
            )

            # Coluna Data / Dia / Horário
            horario_registro = registro.get("horario") or ""
            bloco_data = 24.2 if tem_horario else 16.4
            topo_texto = y - max(2.6, (altura_registro - bloco_data) / 2.0)
            c.setFont(neg, 8.2)
            c.setFillColor(escura)
            c.drawCentredString(
                x0 + col_data / 2.0,
                topo_texto - 7.4,
                f"{registro['data']:%d/%m}",
            )
            c.setFont(reg, 5.9)
            c.setFillColor(cinza)
            c.drawCentredString(
                x0 + col_data / 2.0,
                topo_texto - 15.2,
                registro["dia_semana"],
            )
            if tem_horario:
                c.setFont(neg, 6.3)
                c.setFillColor(principal)
                c.drawCentredString(
                    x0 + col_data / 2.0,
                    topo_texto - 23.2,
                    horario_registro or "—",
                )

            x = x0 + col_data
            for funcao in lista_funcoes:
                linhas_celula = celulas[funcao]
                vazio = not registro["funcoes"].get(funcao)
                bloco = len(linhas_celula) * 8.8
                topo_celula = y - max(2.6, (altura_registro - bloco) / 2.0)
                c.setFont(reg, tam_corpo)
                c.setFillColor(cinza_claro if vazio else texto)
                for pos, linha in enumerate(linhas_celula):
                    c.drawCentredString(
                        x + col_funcao / 2.0,
                        topo_celula - 6.6 - pos * 8.8,
                        linha,
                    )
                # Linha vertical da grade
                c.setStrokeColor(grade)
                c.setLineWidth(0.35)
                c.line(x, y - altura_registro, x, y)
                x += col_funcao

            if tem_obs:
                linhas_obs = celulas.get("__obs__", [""])
                vazio_obs = not registro.get("observacoes")
                bloco_obs = len(linhas_obs) * 7.6
                topo_obs = y - max(2.6, (altura_registro - bloco_obs) / 2.0)
                c.setFont(reg, 5.9)
                c.setFillColor(cinza_claro if vazio_obs else texto)
                for pos, linha in enumerate(linhas_obs):
                    c.drawCentredString(
                        x + col_obs / 2.0,
                        topo_obs - 5.8 - pos * 7.6,
                        linha,
                    )
                c.setStrokeColor(grade)
                c.setLineWidth(0.35)
                c.line(x, y - altura_registro, x, y)
                x += col_obs

            # Linha horizontal da grade
            c.setStrokeColor(grade)
            c.setLineWidth(0.4)
            c.line(x0, y - altura_registro, x0 + largura_tabela, y - altura_registro)
            y -= altura_registro

        # Moldura externa da tabela
        c.setStrokeColor(_misturar(principal, branco, 0.55))
        c.setLineWidth(0.7)
        c.rect(
            x0,
            y,
            largura_tabela,
            y_topo - y,
            fill=0,
            stroke=1,
        )

        # Rodapé
        c.setStrokeColor(_misturar(principal, branco, 0.65))
        c.setLineWidth(0.5)
        c.line(margem_x, 26, largura - margem_x, 26)
        c.setFont(reg, 7.0)
        c.setFillColor(cinza)
        c.drawString(
            margem_x,
            15,
            f"Pastoral dos Coroinhas • {capela_limpa} • "
            f"Escala Mensal — {nome_mes} de {ano_int}",
        )
        c.drawCentredString(
            largura / 2.0,
            15,
            f"Gerado em {date.today():%d/%m/%Y}",
        )
        pagina_txt = (
            f"Página {numero_pagina} de {total_paginas}"
            if total_paginas > 1
            else "Página 1"
        )
        c.drawRightString(largura - margem_x, 15, pagina_txt)
        c.restoreState()
        c.showPage()

    c.save()
    return buffer.getvalue()
