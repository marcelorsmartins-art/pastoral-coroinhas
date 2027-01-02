# -*- coding: utf-8 -*-
"""Backup completo dos dados da Pastoral em Excel (.xlsx).

Gera um arquivo com quatro abas: ``Coroinhas``, ``Escalas``,
``Participacoes`` e ``Caixa`` (livro-caixa da pastoral).
Os dados são lidos da mesma camada usada pelo app (Supabase ou SQLite local).
"""

from __future__ import annotations

import io
import json
from datetime import date, datetime
from typing import Any, Sequence

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

import database as db

CABECALHOS_COROINHAS: tuple[str, ...] = (
    "ID",
    "Nome",
    "Data de Nascimento",
    "Data de Ingresso",
    "Nome do Pai",
    "Nome da Mãe",
    "Telefone/WhatsApp dos Pais",
    "Foto",
    "Ativo",
    "Nível de Experiência",
    "Restrições de Dias",
    "Indisponível Até",
    "Pontos do Quiz",
    "Tamanho da Túnica",
    "Tamanho da Sobrepeliz",
    "Cargo",
)
CABECALHOS_ESCALAS: tuple[str, ...] = (
    "ID",
    "Data da Missa",
    "Dia da Semana",
    "Capela",
    "Responsáveis",
    "Funções (JSON)",
    "Horário",
    "Observações",
    "Tipo de Celebração",
    "Criado em",
)
CABECALHOS_PARTICIPACOES: tuple[str, ...] = (
    "ID",
    "ID da Escala",
    "Data da Missa",
    "Capela",
    "ID do Coroinha",
    "Nome do Coroinha",
    "Função",
    "Status",
)


CABECALHOS_CAIXA: tuple[str, ...] = (
    "ID",
    "Data do Movimento",
    "Tipo",
    "Descrição",
    "Categoria",
    "Forma de Pagamento",
    "Responsável",
    "Valor",
    "Comprovante",
    "ID da Campanha",
    "Criado em",
    "Atualizado em",
)


def _neutralizar_formula(texto: str) -> str:
    """Evita que textos iniciados por =, +, - ou @ virem fórmulas no Excel."""
    if not texto:
        return texto
    if texto[0] in ("=", "+", "-", "@", "\t", "\r", "\n"):
        return "'" + texto
    sem_espacos = texto.lstrip()
    if sem_espacos and sem_espacos[0] in ("=", "+", "-", "@", "\t", "\r", "\n"):
        return "'" + texto
    return texto


def _valor_celula(valor: Any) -> Any:
    """Converte valores especiais em algo que o Excel grava bem."""
    if valor is None:
        return None
    if isinstance(valor, bool):
        return valor
    if isinstance(valor, (int, float)):
        return valor
    if isinstance(valor, str):
        return _neutralizar_formula(valor)
    if isinstance(valor, (datetime, date)):
        return valor.isoformat()
    if isinstance(valor, (dict, list, tuple)):
        return _neutralizar_formula(json.dumps(valor, ensure_ascii=False))
    return _neutralizar_formula(str(valor))


def _escrever_aba(
    workbook: Workbook,
    titulo: str,
    cabecalhos: Sequence[str],
    linhas: Sequence[Sequence[Any]],
) -> None:
    planilha = workbook.create_sheet(title=titulo)
    planilha.append(list(cabecalhos))
    for linha in linhas:
        planilha.append([_valor_celula(valor) for valor in linha])

    estilo_cabecalho = Font(bold=True, color="FFFFFF")
    preenchimento = PatternFill("solid", fgColor="2F5D9E")
    for celula in planilha[1]:
        celula.font = estilo_cabecalho
        celula.fill = preenchimento
        celula.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    planilha.freeze_panes = "A2"

    for indice, cabecalho in enumerate(cabecalhos, start=1):
        maior = len(str(cabecalho))
        for linha in range(2, planilha.max_row + 1):
            conteudo = planilha.cell(row=linha, column=indice).value
            if conteudo is not None:
                maior = max(maior, len(str(conteudo)))
        planilha.column_dimensions[get_column_letter(indice)].width = min(
            max(maior + 2, 12), 52
        )


def _linha_coroinha(coroinha: dict[str, Any]) -> list[Any]:
    return [
        coroinha.get("id"),
        coroinha.get("nome"),
        coroinha.get("data_nascimento"),
        coroinha.get("data_ingresso"),
        coroinha.get("nome_pai"),
        coroinha.get("nome_mae"),
        coroinha.get("telefone_pais"),
        coroinha.get("foto_path"),
        "Sim" if int(coroinha.get("ativo") or 0) else "Não",
        db._nivel_experiencia_seguro(coroinha.get("nivel_experiencia")),
        coroinha.get("restricoes_dias"),
        coroinha.get("indisponivel_ate"),
        int(coroinha.get("pontos_quiz") or 0),
        db._tamanho_tunica_seguro(coroinha.get("tamanho_tunica")),
        db._tamanho_sobrepeliz_seguro(coroinha.get("tamanho_sobrepeliz")),
        db._cargo_seguro(coroinha.get("cargo")),
    ]


def _linha_escala(escala: dict[str, Any]) -> list[Any]:
    funcoes_json = escala.get("funcoes_json")
    if not funcoes_json and escala.get("funcoes") is not None:
        funcoes_json = json.dumps(escala.get("funcoes"), ensure_ascii=False)
    return [
        escala.get("id"),
        escala.get("data_missa"),
        escala.get("dia_semana"),
        escala.get("capela"),
        escala.get("responsaveis"),
        funcoes_json,
        escala.get("horario"),
        escala.get("observacoes"),
        escala.get("tipo_celebracao"),
        escala.get("criado_em"),
    ]


def _linha_participacao(participacao: dict[str, Any]) -> list[Any]:
    return [
        participacao.get("id"),
        participacao.get("escala_id"),
        participacao.get("data_missa"),
        participacao.get("capela"),
        participacao.get("coroinha_id"),
        participacao.get("nome"),
        participacao.get("funcao"),
        participacao.get("status"),
    ]


def _linha_caixa(movimento: dict[str, Any]) -> list[Any]:
    return [
        movimento.get("id"),
        movimento.get("data_movimento"),
        movimento.get("tipo"),
        movimento.get("descricao"),
        movimento.get("categoria") or "Geral",
        movimento.get("forma_pagamento") or "",
        movimento.get("responsavel"),
        movimento.get("valor"),
        movimento.get("comprovante") or "",
        movimento.get("campanha_id"),
        movimento.get("criado_em"),
        movimento.get("atualizado_em"),
    ]


def gerar_backup_xlsx(
    coroinhas: Sequence[dict[str, Any]] | None = None,
    escalas: Sequence[dict[str, Any]] | None = None,
    participacoes: Sequence[dict[str, Any]] | None = None,
    movimentos_caixa: Sequence[dict[str, Any]] | None = None,
) -> bytes:
    """Monta o backup completo em Excel e devolve os bytes do arquivo .xlsx.

    Quando uma lista não é informada, ela é buscada no banco (Supabase ou
    SQLite local, conforme a configuração ativa).
    """
    if coroinhas is None:
        coroinhas = db.listar_coroinhas()
    if escalas is None:
        escalas = db.listar_escalas()
    if participacoes is None:
        participacoes = db.listar_participacoes()
    if movimentos_caixa is None:
        movimentos_caixa = db.listar_movimentos_caixa()

    workbook = Workbook()
    # Remove a planilha padrão ("Sheet") para ficar só com as abas do backup.
    padrao = workbook.active
    workbook.remove(padrao)

    _escrever_aba(
        workbook,
        "Coroinhas",
        CABECALHOS_COROINHAS,
        [_linha_coroinha(c) for c in coroinhas],
    )
    _escrever_aba(
        workbook,
        "Escalas",
        CABECALHOS_ESCALAS,
        [_linha_escala(e) for e in escalas],
    )
    _escrever_aba(
        workbook,
        "Participacoes",
        CABECALHOS_PARTICIPACOES,
        [_linha_participacao(p) for p in participacoes],
    )
    _escrever_aba(
        workbook,
        "Caixa",
        CABECALHOS_CAIXA,
        [_linha_caixa(m) for m in movimentos_caixa],
    )

    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def nome_arquivo_backup(agora: datetime | None = None) -> str:
    """Nome sugerido do arquivo de backup, com data e hora."""
    momento = agora or datetime.now()
    return f"backup_coroinhas_{momento:%Y%m%d_%H%M%S}.xlsx"
