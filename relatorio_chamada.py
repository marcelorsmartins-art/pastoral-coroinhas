# -*- coding: utf-8 -*-
"""Exportação da Chamada / Presença (folha de chamada e listas de reuniões).

Módulo independente do Streamlit: recebe a escala/participações ou a reunião e
as listas de presentes/ausentes já produzidas pelo backend/``chamada_utils`` e
gera arquivos CSV (separador ``;``, UTF-8 com BOM) e PDF (ReportLab, A4) para
impressão, mural e WhatsApp.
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
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

BASE_DIR = Path(__file__).resolve().parent
PASTA_FONTES = BASE_DIR / "fonts"

COR_BORDO = colors.HexColor("#6B1F3A")
COR_BORDO_ESCURO = colors.HexColor("#4A1428")
COR_OURO = colors.HexColor("#C9A227")
COR_CREME = colors.HexColor("#FFF9EE")
COR_ZEBRA = colors.HexColor("#FBF4E8")
COR_TINTA = colors.HexColor("#3B2A20")

CABECALHOS_CSV_CHAMADA: tuple[str, ...] = (
    "Data",
    "Dia da Semana",
    "Capela",
    "Responsáveis",
    "Função",
    "Coroinha",
    "Status",
    "Substituiu",
    "Chamada Realizada",
)

CABECALHOS_CSV_REUNIAO: tuple[str, ...] = (
    "Data",
    "Tema",
    "Nome",
    "Situação",
)


@lru_cache(maxsize=1)
def _fontes() -> dict[str, str]:
    """Registra as fontes DejaVu do projeto (com fallback para as do PDF)."""
    candidatos = {
        "regular": ("RelatorioChamadaRegular", "DejaVuSans.ttf", "Helvetica"),
        "negrito": ("RelatorioChamadaNegrito", "DejaVuSans-Bold.ttf", "Helvetica-Bold"),
        "titulo": ("RelatorioChamadaTitulo", "DejaVuSerif-Bold.ttf", "Times-Bold"),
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


_PREFIXOS_FORMULA = ("=", "+", "-", "@", "\t", "\r")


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


def chamada_tem_marcacoes(participacoes: Sequence[Mapping[str, Any]]) -> bool:
    """``True`` se alguma participação saiu do status padrão 'Presente'."""
    return any(
        str(p.get("status") or "Presente") != "Presente" for p in participacoes
    )


def folha_chamada_em_branco(
    escala: Mapping[str, Any], participacoes: Sequence[Mapping[str, Any]]
) -> bool:
    """Folha para imprimir em branco: chamada pendente e sem marcações."""
    try:
        realizada = int(escala.get("chamada_realizada") or 0) == 1
    except (TypeError, ValueError):
        realizada = False
    return not realizada and not chamada_tem_marcacoes(participacoes)


def _status_para_folha(
    participacao: Mapping[str, Any], em_branco: bool
) -> str:
    if em_branco:
        return "Pendente"
    status = str(participacao.get("status") or "Presente")
    if status == "Faltou":
        return "Faltou"
    if status == "Substituido":
        return "Substituído"
    return "Presente"


def _nome_item(item: Any) -> str:
    if isinstance(item, Mapping):
        return str(item.get("nome") or "").strip() or "—"
    return str(item or "").strip() or "—"


def gerar_csv_chamada(
    escala: Mapping[str, Any],
    participacoes: Sequence[Mapping[str, Any]],
) -> bytes:
    """Gera o CSV da folha de chamada de uma missa."""
    if not participacoes:
        raise ValueError("Não há coroinhas nesta escala para exportar.")
    em_branco = folha_chamada_em_branco(escala, participacoes)
    realizada = str(escala.get("chamada_realizada") or "0") in ("1", "True", "true")
    data_txt = formatar_data_br(escala.get("data_missa"))
    dia = str(escala.get("dia_semana") or "")
    capela = str(escala.get("capela") or "")
    responsaveis = str(escala.get("responsaveis") or "")
    saida = io.StringIO(newline="")
    escritor = csv.writer(saida, delimiter=";", lineterminator="\n")
    escritor.writerow(CABECALHOS_CSV_CHAMADA)
    for p in participacoes:
        status = _status_para_folha(p, em_branco)
        substituiu = ""
        if status == "Substituído":
            substituiu = str(p.get("substituto_de_nome") or "")
        escritor.writerow(
            [
                _celula_csv(valor)
                for valor in (
                    data_txt,
                    dia,
                    capela,
                    responsaveis,
                    str(p.get("funcao") or ""),
                    str(p.get("nome") or ""),
                    status,
                    substituiu,
                    "Sim" if realizada else "Não",
                )
            ]
        )
    return ("\ufeff" + saida.getvalue()).encode("utf-8")


def gerar_pdf_chamada(
    escala: Mapping[str, Any],
    participacoes: Sequence[Mapping[str, Any]],
    capela: str | None = None,
) -> bytes:
    """Gera a folha de chamada em PDF (A4 retrato) pronta para imprimir."""
    if not participacoes:
        raise ValueError("Não há coroinhas nesta escala para exportar.")
    fontes = _fontes()
    em_branco = folha_chamada_em_branco(escala, participacoes)
    nome_capela = str(capela or escala.get("capela") or "Capela").strip() or "Capela"
    data_txt = formatar_data_br(escala.get("data_missa"))
    dia = str(escala.get("dia_semana") or "").strip()
    status_chamada = (
        "Chamada realizada"
        if str(escala.get("chamada_realizada") or "0") in ("1", "True", "true")
        else "Chamada pendente"
    )
    presentes = sum(
        1 for p in participacoes if _status_para_folha(p, em_branco) == "Presente"
    )
    faltas = sum(
        1 for p in participacoes if _status_para_folha(p, em_branco) == "Faltou"
    )
    substituicoes = sum(
        1 for p in participacoes if _status_para_folha(p, em_branco) == "Substituído"
    )

    buffer = io.BytesIO()
    documento = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=1.2 * cm,
        rightMargin=1.2 * cm,
        topMargin=1.1 * cm,
        bottomMargin=1.1 * cm,
        title=f"Folha de Chamada — {data_txt}",
        author="Pastoral dos Coroinhas",
    )
    estilo_titulo = ParagraphStyle(
        "TituloChamada",
        fontName=fontes["titulo"],
        fontSize=18,
        leading=21,
        textColor=COR_BORDO_ESCURO,
        alignment=1,
        spaceAfter=2,
    )
    estilo_subtitulo = ParagraphStyle(
        "SubtituloChamada",
        fontName=fontes["negrito"],
        fontSize=10.5,
        leading=13,
        textColor=COR_BORDO,
        alignment=1,
    )
    estilo_info = ParagraphStyle(
        "InfoChamada",
        fontName=fontes["regular"],
        fontSize=8.4,
        leading=10.5,
        textColor=colors.HexColor("#6F6258"),
        alignment=1,
        spaceBefore=2,
    )
    estilo_cabecalho = ParagraphStyle(
        "CabecalhoChamada",
        fontName=fontes["negrito"],
        fontSize=8.2,
        leading=10,
        textColor=colors.white,
        alignment=1,
    )
    estilo_celula = ParagraphStyle(
        "CelulaChamada",
        fontName=fontes["regular"],
        fontSize=8.5,
        leading=10.5,
        textColor=COR_TINTA,
    )
    estilo_presenca = ParagraphStyle(
        "PresencaChamada",
        parent=estilo_celula,
        fontSize=8.3,
        leading=10.5,
        alignment=1,
    )

    elementos: list[Any] = [
        Paragraph("Folha de Chamada — Missa", estilo_titulo),
        Paragraph(
            _escapar(f"PASTORAL DOS COROINHAS • {nome_capela}"), estilo_subtitulo
        ),
        Paragraph(
            _escapar(
                f"Data: {data_txt}"
                + (f" • {dia}" if dia else "")
                + f" • {status_chamada}"
                + f" • Emitido em {date.today().strftime('%d/%m/%Y')}"
            ),
            estilo_info,
        ),
        Paragraph(
            _escapar(
                f"Escalados: {len(participacoes)} • Presentes: {presentes} • "
                f"Faltas: {faltas} • Substituições: {substituicoes}"
            ),
            estilo_info,
        ),
    ]
    responsaveis = str(escala.get("responsaveis") or "").strip()
    if responsaveis:
        elementos.append(
            Paragraph(_escapar(f"Responsáveis da Equipe: {responsaveis}"), estilo_info)
        )
    elementos.append(Spacer(1, 0.35 * cm))

    cabecalhos = ["Função", "Coroinha", "Presença"]
    dados: list[list[Any]] = [
        [Paragraph(_escapar(h), estilo_cabecalho) for h in cabecalhos]
    ]
    for p in participacoes:
        status = _status_para_folha(p, em_branco)
        if status == "Pendente":
            presenca_txt = "[  ] Presente     [  ] Faltou"
        elif status == "Substituído":
            original = str(p.get("substituto_de_nome") or "").strip()
            if original:
                presenca_txt = f"Substituído — {p.get('nome') or 'Coroinha'} substituiu {original}"
            else:
                presenca_txt = "Substituído — serviu como substituto"
        else:
            presenca_txt = status
        dados.append(
            [
                Paragraph(_escapar(p.get("funcao") or "—"), estilo_celula),
                Paragraph(_escapar(p.get("nome") or "—"), estilo_celula),
                Paragraph(_escapar(presenca_txt), estilo_presenca),
            ]
        )

    tabela = Table(dados, colWidths=[4.0 * cm, 6.2 * cm, 8.3 * cm], repeatRows=1)
    tabela.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), COR_BORDO),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#D8C7A8")),
                ("LINEBELOW", (0, 0), (-1, 0), 1.0, COR_OURO),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, COR_ZEBRA]),
            ]
        )
    )
    elementos.extend(
        [
            tabela,
            Spacer(1, 0.7 * cm),
            Paragraph(
                "Observações: ______________________________________________________"
                "____________________",
                estilo_celula,
            ),
            Spacer(1, 0.55 * cm),
            Paragraph(
                "Assinatura do(a) coordenador(a): ____________________________________"
                "____________________",
                estilo_celula,
            ),
        ]
    )
    documento.build(elementos)
    return buffer.getvalue()


def gerar_csv_lista_reuniao(
    reuniao: Mapping[str, Any],
    presentes: Sequence[Any],
    ausentes: Sequence[Any],
) -> bytes:
    """Gera o CSV da lista de presença de uma reunião/ensaio."""
    data_txt = formatar_data_br(reuniao.get("data_reuniao"))
    tema = str(reuniao.get("tema") or "")
    saida = io.StringIO(newline="")
    escritor = csv.writer(saida, delimiter=";", lineterminator="\n")
    escritor.writerow(CABECALHOS_CSV_REUNIAO)
    for nome in presentes:
        escritor.writerow(
            [_celula_csv(valor) for valor in (data_txt, tema, _nome_item(nome), "Presente")]
        )
    for nome in ausentes:
        escritor.writerow(
            [_celula_csv(valor) for valor in (data_txt, tema, _nome_item(nome), "Ausente")]
        )
    return ("\ufeff" + saida.getvalue()).encode("utf-8")


def gerar_pdf_lista_reuniao(
    reuniao: Mapping[str, Any],
    presentes: Sequence[Any],
    ausentes: Sequence[Any],
    capela: str = "Capela São Sebastião",
) -> bytes:
    """Gera a lista de presença de uma reunião/ensaio em PDF (A4 retrato)."""
    fontes = _fontes()
    data_txt = formatar_data_br(reuniao.get("data_reuniao"))
    tema = str(reuniao.get("tema") or "—")
    observacoes = str(reuniao.get("observacoes") or "").strip()
    total = len(presentes) + len(ausentes)
    percentual = round(len(presentes) / total * 100, 1) if total else 0.0
    pct_txt = f"{percentual:.1f}%".replace(".", ",")

    buffer = io.BytesIO()
    documento = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=1.2 * cm,
        rightMargin=1.2 * cm,
        topMargin=1.1 * cm,
        bottomMargin=1.1 * cm,
        title=f"Lista de Presença — {tema}",
        author="Pastoral dos Coroinhas",
    )
    estilo_titulo = ParagraphStyle(
        "TituloListaReuniao",
        fontName=fontes["titulo"],
        fontSize=17,
        leading=20,
        textColor=COR_BORDO_ESCURO,
        alignment=1,
        spaceAfter=2,
    )
    estilo_subtitulo = ParagraphStyle(
        "SubtituloListaReuniao",
        fontName=fontes["negrito"],
        fontSize=11,
        leading=14,
        textColor=COR_BORDO,
        alignment=1,
    )
    estilo_info = ParagraphStyle(
        "InfoListaReuniao",
        fontName=fontes["regular"],
        fontSize=8.6,
        leading=11,
        textColor=colors.HexColor("#6F6258"),
        alignment=1,
        spaceBefore=2,
    )
    estilo_cabecalho = ParagraphStyle(
        "CabecalhoListaReuniao",
        fontName=fontes["negrito"],
        fontSize=8.4,
        leading=10,
        textColor=colors.white,
        alignment=1,
    )
    estilo_celula = ParagraphStyle(
        "CelulaListaReuniao",
        fontName=fontes["regular"],
        fontSize=9,
        leading=11.5,
        textColor=COR_TINTA,
    )

    elementos: list[Any] = [
        Paragraph("Lista de Presença — Reunião / Ensaio", estilo_titulo),
        Paragraph(_escapar(f"PASTORAL DOS COROINHAS • {capela}"), estilo_subtitulo),
        Paragraph(_escapar(tema), estilo_subtitulo),
        Paragraph(
            _escapar(
                f"Data: {data_txt} • Presentes: {len(presentes)} de {total} "
                f"({pct_txt}) • Ausentes: {len(ausentes)}"
            ),
            estilo_info,
        ),
    ]
    if observacoes:
        elementos.append(
            Paragraph(_escapar(f"Observações: {observacoes}"), estilo_info)
        )
    elementos.append(Spacer(1, 0.35 * cm))

    linhas: list[tuple[str, str]] = [
        (_nome_item(item), "Presente") for item in presentes
    ] + [(_nome_item(item), "Ausente") for item in ausentes]
    if not linhas:
        elementos.append(
            Paragraph(
                "Nenhum coroinha marcado como presente ou ativo cadastrado.",
                estilo_celula,
            )
        )
    else:
        dados: list[list[Any]] = [
            [
                Paragraph(_escapar(texto), estilo_cabecalho)
                for texto in ("Nome", "Situação", "Assinatura")
            ]
        ]
        for nome, situacao in linhas:
            dados.append(
                [
                    Paragraph(_escapar(nome), estilo_celula),
                    Paragraph(_escapar(situacao), estilo_celula),
                    Paragraph("_______________________________", estilo_celula),
                ]
            )
        tabela = Table(dados, colWidths=[8.2 * cm, 3.2 * cm, 7.1 * cm], repeatRows=1)
        tabela.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), COR_BORDO),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#D8C7A8")),
                    ("LINEBELOW", (0, 0), (-1, 0), 1.0, COR_OURO),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("LEFTPADDING", (0, 0), (-1, -1), 4),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, COR_ZEBRA]),
                ]
            )
        )
        elementos.append(tabela)
    documento.build(elementos)
    return buffer.getvalue()
