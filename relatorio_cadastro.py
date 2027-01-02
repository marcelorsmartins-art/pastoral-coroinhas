# -*- coding: utf-8 -*-
"""Exportação da lista de coroinhas (CSV e PDF).

Módulo independente do Streamlit: recebe a lista já filtrada/ordenada pela aba
Cadastro de Coroinhas e gera arquivos CSV (separador ``;``, UTF-8 com BOM) e PDF
(ReportLab, A4 paisagem) para impressão ou compartilhamento com os
coordenadores.
"""

from __future__ import annotations

import csv
import html
import io
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any, Mapping, Sequence

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

import cadastro_utils as cu

BASE_DIR = Path(__file__).resolve().parent
PASTA_FONTES = BASE_DIR / "fonts"

COR_BORDO = colors.HexColor("#6B1F3A")
COR_BORDO_ESCURO = colors.HexColor("#4A1428")
COR_OURO = colors.HexColor("#C9A227")
COR_CREME = colors.HexColor("#FFF9EE")
COR_ZEBRA = colors.HexColor("#FBF4E8")
COR_TINTA = colors.HexColor("#3B2A20")

CABECALHOS_CSV: tuple[str, ...] = (
    "Nome",
    "Cargo",
    "Nível",
    "Data de Nascimento",
    "Data de Ingresso",
    "Nome do Pai",
    "Nome da Mãe",
    "Telefone/WhatsApp",
    "Disponibilidade",
    "Tamanho da Túnica",
    "Status",
    "Pendências",
)

_PREFIXOS_FORMULA = ("=", "+", "-", "@", "\t", "\r")


@lru_cache(maxsize=1)
def _fontes() -> dict[str, str]:
    """Registra as fontes DejaVu do projeto (com fallback para as do PDF)."""
    candidatos = {
        "regular": ("RelatorioCadastroRegular", "DejaVuSans.ttf", "Helvetica"),
        "negrito": ("RelatorioCadastroNegrito", "DejaVuSans-Bold.ttf", "Helvetica-Bold"),
        "titulo": ("RelatorioCadastroTitulo", "DejaVuSerif-Bold.ttf", "Times-Bold"),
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


def _escapar(texto: Any) -> str:
    """Escapa ``&``, ``<`` e ``>`` para o parser de Paragraph do ReportLab."""
    return html.escape(str(texto or ""), quote=False)


def _celula_csv(valor: Any) -> str:
    """Neutraliza células que o Excel/Calc interpretaria como fórmula."""
    texto = "" if valor is None else str(valor)
    sem_espacos = texto.lstrip(" ")
    if texto and (
        texto[0] in _PREFIXOS_FORMULA
        or (sem_espacos and sem_espacos[0] in ("=", "+", "-", "@"))
    ):
        return "'" + texto
    return texto


def formatar_data_br(valor: Any) -> str:
    """Formata ``date``/ISO/``DD/MM/AAAA`` como ``DD/MM/AAAA``."""
    if isinstance(valor, datetime):
        return valor.strftime("%d/%m/%Y")
    if isinstance(valor, date):
        return valor.strftime("%d/%m/%Y")
    texto = str(valor or "").strip()
    if not texto:
        return ""
    for formato, recorte in (("%Y-%m-%d", 10), ("%d/%m/%Y", 10)):
        try:
            return datetime.strptime(texto[:recorte], formato).strftime("%d/%m/%Y")
        except ValueError:
            continue
    return texto


def _texto_responsaveis(coroinha: Mapping[str, Any]) -> str:
    pai = str(coroinha.get("nome_pai") or "").strip()
    mae = str(coroinha.get("nome_mae") or "").strip()
    if pai and mae:
        return f"Pai: {pai} • Mãe: {mae}"
    if pai:
        return f"Pai: {pai}"
    if mae:
        return f"Mãe: {mae}"
    return "—"


def _linha_coroinha(coroinha: Mapping[str, Any]) -> list[str]:
    return [
        str(coroinha.get("nome") or ""),
        str(coroinha.get("cargo") or "Coroinha"),
        cu._normalizar_nivel(coroinha.get("nivel_experiencia")),
        formatar_data_br(coroinha.get("data_nascimento")),
        formatar_data_br(coroinha.get("data_ingresso")),
        str(coroinha.get("nome_pai") or ""),
        str(coroinha.get("nome_mae") or ""),
        str(coroinha.get("telefone_pais") or ""),
        cu._disponibilidade(coroinha),
        str(coroinha.get("tamanho_tunica") or "Não informada"),
        "Ativo" if cu._esta_ativo(coroinha) else "Inativo",
        "; ".join(cu.pendencias_coroinha(coroinha)),
    ]


def gerar_csv_coroinhas(
    coroinhas: Sequence[Mapping[str, Any]],
) -> bytes:
    """Gera o CSV da lista de coroinhas (separador ``;``, UTF-8 com BOM)."""
    if not coroinhas:
        raise ValueError("Não há coroinhas na lista filtrada para exportar.")
    saida = io.StringIO(newline="")
    escritor = csv.writer(saida, delimiter=";", lineterminator="\n")
    escritor.writerow(CABECALHOS_CSV)
    for coroinha in coroinhas:
        escritor.writerow([_celula_csv(valor) for valor in _linha_coroinha(coroinha)])
    return ("\ufeff" + saida.getvalue()).encode("utf-8")


def gerar_pdf_coroinhas(
    coroinhas: Sequence[Mapping[str, Any]],
    titulo: str = "Cadastro de Coroinhas",
    subtitulo: str = "Todos os cadastros",
    capela: str = "Capela São Sebastião",
) -> bytes:
    """Gera um relatório PDF em A4 paisagem com a lista filtrada/ordenada."""
    if not coroinhas:
        raise ValueError("Não há coroinhas na lista filtrada para exportar.")
    fontes = _fontes()
    buffer = io.BytesIO()
    documento = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        leftMargin=1.1 * cm,
        rightMargin=1.1 * cm,
        topMargin=1.0 * cm,
        bottomMargin=1.0 * cm,
        title=titulo,
        author="Pastoral dos Coroinhas",
    )
    estilo_titulo = ParagraphStyle(
        "TituloCadastro",
        fontName=fontes["titulo"],
        fontSize=19,
        leading=22,
        textColor=COR_BORDO_ESCURO,
        alignment=1,
        spaceAfter=2,
    )
    estilo_subtitulo = ParagraphStyle(
        "SubtituloCadastro",
        fontName=fontes["negrito"],
        fontSize=10.5,
        leading=13,
        textColor=COR_BORDO,
        alignment=1,
    )
    estilo_info = ParagraphStyle(
        "InfoCadastro",
        fontName=fontes["regular"],
        fontSize=8,
        leading=10,
        textColor=colors.HexColor("#6F6258"),
        alignment=1,
        spaceBefore=2,
    )
    estilo_cabecalho = ParagraphStyle(
        "CabecalhoCadastro",
        fontName=fontes["negrito"],
        fontSize=7.5,
        leading=9,
        textColor=colors.white,
        alignment=1,
    )
    estilo_celula = ParagraphStyle(
        "CelulaCadastro",
        fontName=fontes["regular"],
        fontSize=7.2,
        leading=9,
        textColor=COR_TINTA,
    )
    estilo_centro = ParagraphStyle(
        "CentroCadastro",
        parent=estilo_celula,
        alignment=1,
    )

    elementos: list[Any] = [
        Paragraph(_escapar(titulo), estilo_titulo),
        Paragraph(
            _escapar(f"PASTORAL DOS COROINHAS • {capela}"),
            estilo_subtitulo,
        ),
        Paragraph(
            _escapar(
                f"{subtitulo} • Emitido em {date.today().strftime('%d/%m/%Y')} • "
                f"{len(coroinhas)} pessoa(s)"
            ),
            estilo_info,
        ),
        Spacer(1, 0.35 * cm),
    ]

    cabecalhos = [
        "Nome",
        "Cargo",
        "Nível",
        "Nasc.",
        "Ingresso",
        "Responsáveis",
        "Telefone",
        "Túnica",
        "Status",
    ]
    dados: list[list[Any]] = [
        [Paragraph(_escapar(texto), estilo_cabecalho) for texto in cabecalhos]
    ]
    for coroinha in coroinhas:
        linha = _linha_coroinha(coroinha)
        dados.append(
            [
                Paragraph(_escapar(linha[0]), estilo_celula),
                Paragraph(_escapar(linha[1]), estilo_celula),
                Paragraph(_escapar(linha[2]), estilo_centro),
                Paragraph(_escapar(linha[3] or "—"), estilo_centro),
                Paragraph(_escapar(linha[4] or "—"), estilo_centro),
                Paragraph(_escapar(_texto_responsaveis(coroinha)), estilo_celula),
                Paragraph(_escapar(linha[7] or "—"), estilo_celula),
                Paragraph(_escapar(linha[9]), estilo_centro),
                Paragraph(_escapar(linha[10]), estilo_centro),
            ]
        )

    larguras = [
        5.7 * cm,
        2.9 * cm,
        2.0 * cm,
        1.8 * cm,
        1.8 * cm,
        5.3 * cm,
        2.5 * cm,
        1.6 * cm,
        1.4 * cm,
    ]
    tabela = Table(dados, colWidths=larguras, repeatRows=1)
    tabela.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), COR_BORDO),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#D8C7A8")),
                ("LINEBELOW", (0, 0), (-1, 0), 1.0, COR_OURO),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, COR_ZEBRA]),
            ]
        )
    )
    elementos.append(tabela)
    documento.build(elementos)
    return buffer.getvalue()
