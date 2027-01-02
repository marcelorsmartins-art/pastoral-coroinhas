# -*- coding: utf-8 -*-
"""Relatórios da Sacristia & Caixa (PDF/CSV) e checklist de vestes.

Módulo independente do Streamlit:

- ``gerar_pdf_caixa_mensal``: prestação de contas mensal (saldo anterior,
  entradas, saídas, saldo final, movimentações e campos de assinatura);
- ``gerar_csv_caixa``: planilha CSV (separador ``;``, UTF-8 com BOM);
- ``gerar_pdf_checklist_vestes``: checklist imprimível das vestes separadas
  por celebração (nome, função, túnica e sobrepeliz).
"""

from __future__ import annotations

import csv
import html
import io
import math
from datetime import date, datetime
from pathlib import Path
from typing import Any, Mapping, Sequence

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

import sacristia_utils as su

BASE_DIR = Path(__file__).resolve().parent
PASTA_FONTES = BASE_DIR / "fonts"

MESES = (
    "janeiro", "fevereiro", "março", "abril", "maio", "junho",
    "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
)

COR_BORDO = colors.HexColor("#6B1F3A")
COR_BORDO_ESCURO = colors.HexColor("#4A1428")
COR_OURO = colors.HexColor("#C9A227")
COR_CREME = colors.HexColor("#FFF9EE")
COR_ZEBRA = colors.HexColor("#FBF4E8")
COR_TINTA = colors.HexColor("#2B2226")
COR_VERDE = colors.HexColor("#1B6E3A")
COR_RUBRO = colors.HexColor("#A61B1B")

_PREFIXOS_FORMULA = ("=", "+", "-", "@", "\t", "\r")


def _fontes() -> dict[str, str]:
    """Registra as fontes DejaVu do projeto (com fallback para as do PDF)."""
    candidatos = {
        "regular": ("RelatorioSacristiaRegular", "DejaVuSans.ttf", "Helvetica"),
        "negrito": ("RelatorioSacristiaNegrito", "DejaVuSans-Bold.ttf", "Helvetica-Bold"),
        "titulo": ("RelatorioSacristiaTitulo", "DejaVuSerif-Bold.ttf", "Times-Bold"),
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


def _escapar(valor: Any) -> str:
    return html.escape(str(valor or ""), quote=False)


def formatar_data_br(valor: Any) -> str:
    """Formata ``date``/ISO/``DD/MM/AAAA`` como ``DD/MM/AAAA``."""
    if isinstance(valor, datetime):
        return valor.strftime("%d/%m/%Y")
    if isinstance(valor, date):
        return valor.strftime("%d/%m/%Y")
    texto = str(valor or "").strip()
    if not texto:
        return ""
    for formato in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(texto[:10], formato).strftime("%d/%m/%Y")
        except ValueError:
            continue
    return texto


def formatar_reais(valor: Any) -> str:
    """Formata um número como ``R$ 1.234,56`` (sem depender de locale)."""
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        numero = 0.0
    if not math.isfinite(numero):
        numero = 0.0
    negativo = numero < 0
    texto = f"{abs(numero):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{'-' if negativo else ''}R$ {texto}"


def _celula_csv(valor: Any) -> str:
    texto = "" if valor is None else str(valor)
    sem_espacos = texto.lstrip()
    if texto and (
        texto[0] in _PREFIXOS_FORMULA
        or (sem_espacos and sem_espacos[0] in ("=", "+", "-", "@"))
    ):
        return "'" + texto
    return texto


def nome_arquivo_caixa_mensal_pdf(ano: int, mes: int) -> str:
    return f"livro_caixa_{int(ano):04d}_{int(mes):02d}.pdf"


def nome_arquivo_caixa_mensal_csv(ano: int, mes: int) -> str:
    return f"livro_caixa_{int(ano):04d}_{int(mes):02d}.csv"


def nome_arquivo_checklist_vestes_pdf(escala: Mapping[str, Any]) -> str:
    data_txt = str(escala.get("data_missa") or "")[:10] or "missa"
    return f"checklist_vestes_{data_txt}.pdf"


def gerar_csv_caixa(movimentos: Sequence[Mapping[str, Any]]) -> bytes:
    """Gera CSV do livro-caixa (separador ``;``, UTF-8 com BOM)."""
    saida = io.StringIO(newline="")
    escritor = csv.writer(saida, delimiter=";", lineterminator="\n")
    escritor.writerow(
        [
            "Data",
            "Tipo",
            "Descrição",
            "Categoria",
            "Forma de Pagamento",
            "Responsável",
            "Valor",
            "Comprovante",
            "ID da Campanha",
        ]
    )
    for movimento in movimentos:
        valor = movimento.get("valor")
        try:
            valor_txt = f"{float(valor):.2f}".replace(".", ",")
        except (TypeError, ValueError):
            valor_txt = ""
        escritor.writerow(
            [
                _celula_csv(valor_parte)
                for valor_parte in (
                    formatar_data_br(movimento.get("data_movimento")),
                    movimento.get("tipo") or "",
                    movimento.get("descricao") or "",
                    movimento.get("categoria") or "",
                    movimento.get("forma_pagamento") or "",
                    movimento.get("responsavel") or "",
                    valor_txt,
                    movimento.get("comprovante") or "",
                    movimento.get("campanha_id") or "",
                )
            ]
        )
    saida.write(
        f"\nTotal de entradas;{su.resumo_periodo(movimentos)['total_entradas']:.2f}"
        .replace(".", ",")
    )
    saida.write(
        f"\nTotal de saídas;{su.resumo_periodo(movimentos)['total_saidas']:.2f}"
        .replace(".", ",")
    )
    saida.write(
        f"\nSaldo;{su.resumo_periodo(movimentos)['saldo']:.2f}".replace(".", ",")
    )
    return ("\ufeff" + saida.getvalue()).encode("utf-8")


def gerar_pdf_caixa_mensal(
    movimentos: Sequence[Mapping[str, Any]],
    ano: int,
    mes: int,
    *,
    nome_pastoral: str = "Pastoral dos Coroinhas",
    campanhas: Sequence[Mapping[str, Any]] | None = None,
) -> bytes:
    """Gera a prestação de contas mensal do livro-caixa em PDF (A4 retrato)."""
    resumo = su.resumo_mensal(movimentos, ano, mes)
    fontes = _fontes()
    nome_mes = MESES[int(mes) - 1]
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=1.5 * cm,
        rightMargin=1.5 * cm,
        topMargin=1.4 * cm,
        bottomMargin=1.4 * cm,
        title=f"Livro-Caixa {nome_mes.capitalize()} {int(ano)}",
        author=nome_pastoral,
    )
    titulo = ParagraphStyle(
        "TituloSacristia",
        fontName=fontes["titulo"],
        fontSize=16,
        leading=20,
        textColor=COR_BORDO_ESCURO,
        alignment=1,
    )
    subtitulo = ParagraphStyle(
        "SubSacristia",
        fontName=fontes["regular"],
        fontSize=10,
        leading=13,
        textColor=COR_BORDO,
        alignment=1,
    )
    normal = ParagraphStyle(
        "NormalSacristia",
        fontName=fontes["regular"],
        fontSize=9,
        leading=12,
        textColor=COR_TINTA,
    )
    negrito = ParagraphStyle(
        "NegritoSacristia",
        fontName=fontes["negrito"],
        fontSize=9,
        leading=12,
        textColor=COR_TINTA,
    )
    peq = ParagraphStyle(
        "PequenaSacristia",
        fontName=fontes["regular"],
        fontSize=7.5,
        leading=10,
        textColor=COR_TINTA,
    )

    historia: list[Any] = [
        Paragraph(_escapar(nome_pastoral), subtitulo),
        Paragraph(
            f"Livro-Caixa — {nome_mes.capitalize()} de {int(ano)}", titulo
        ),
        Spacer(1, 0.25 * cm),
    ]

    cards = [
        ["Saldo anterior", "Entradas do mês", "Saídas do mês", "Saldo final"],
        [
            formatar_reais(resumo["saldo_anterior"]),
            formatar_reais(resumo["total_entradas"]),
            formatar_reais(resumo["total_saidas"]),
            formatar_reais(resumo["saldo_final"]),
        ],
    ]
    tabela_resumo = Table(cards, colWidths=[4.35 * cm] * 4)
    tabela_resumo.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), COR_BORDO),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), fontes["negrito"]),
                ("FONTSIZE", (0, 0), (-1, 0), 8),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("BACKGROUND", (0, 1), (-1, 1), COR_CREME),
                ("FONTNAME", (0, 1), (-1, 1), fontes["negrito"]),
                ("FONTSIZE", (0, 1), (-1, 1), 10),
                ("TEXTCOLOR", (3, 1), (3, 1), COR_RUBRO if resumo["saldo_final"] < 0 else COR_VERDE),
                ("GRID", (0, 0), (-1, -1), 0.5, COR_OURO),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    historia.extend([tabela_resumo, Spacer(1, 0.35 * cm)])

    cabecalho = ["Data", "Tipo", "Descrição", "Categoria", "Pagamento", "Valor"]
    linhas: list[list[Any]] = [[Paragraph(f"<b>{c}</b>", peq) for c in cabecalho]]
    for movimento in resumo["movimentos"]:
        tipo = str(movimento.get("tipo") or "")
        entrada = tipo == "Entrada"
        cor_valor_hex = "#1B6E3A" if entrada else "#A61B1B"
        sinal = "+" if entrada else "−"
        linhas.append(
            [
                Paragraph(_escapar(formatar_data_br(movimento.get("data_movimento"))), peq),
                Paragraph(_escapar(tipo), peq),
                Paragraph(_escapar(movimento.get("descricao") or ""), peq),
                Paragraph(_escapar(movimento.get("categoria") or "Geral"), peq),
                Paragraph(_escapar(movimento.get("forma_pagamento") or "—"), peq),
                Paragraph(
                    f'<font color="{cor_valor_hex}">{_escapar(sinal + " " + formatar_reais(movimento.get("valor")))}</font>',
                    peq,
                ),
            ]
        )
    if len(linhas) == 1:
        linhas.append(
            [
                Paragraph("Nenhuma movimentação neste mês.", peq),
                "", "", "", "", "",
            ]
        )
    larguras = [2.1 * cm, 1.7 * cm, 5.6 * cm, 3.0 * cm, 2.5 * cm, 2.5 * cm]
    tabela = Table(linhas, colWidths=larguras, repeatRows=1)
    estilo_tabela = [
        ("BACKGROUND", (0, 0), (-1, 0), COR_BORDO),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#D8C9AE")),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]
    for indice in range(1, len(linhas)):
        if indice % 2 == 0:
            estilo_tabela.append(("BACKGROUND", (0, indice), (-1, indice), COR_ZEBRA))
    tabela.setStyle(TableStyle(estilo_tabela))
    historia.extend(
        [
            Paragraph("<b>Movimentações do mês</b>", negrito),
            Spacer(1, 0.15 * cm),
            tabela,
            Spacer(1, 0.35 * cm),
        ]
    )

    if campanhas:
        campanhas_ativas = [
            su.resumo_campanha(c, movimentos)
            for c in campanhas
            if int(c.get("ativo") or 0) == 1
        ]
        if campanhas_ativas:
            linhas_camp = [
                [Paragraph("<b>Campanha</b>", peq), Paragraph("<b>Meta</b>", peq),
                 Paragraph("<b>Arrecadado</b>", peq), Paragraph("<b>%</b>", peq)]
            ]
            for c in campanhas_ativas:
                linhas_camp.append(
                    [
                        Paragraph(_escapar(c["nome"]), peq),
                        Paragraph(formatar_reais(c["meta"]), peq),
                        Paragraph(formatar_reais(c["arrecadado"]), peq),
                        Paragraph(f"{c['percentual']:.1f}%", peq),
                    ]
                )
            tab_camp = Table(
                linhas_camp,
                colWidths=[7.4 * cm, 2.6 * cm, 2.8 * cm, 2.0 * cm],
                repeatRows=1,
            )
            tab_camp.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), COR_BORDO),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#D8C9AE")),
                        ("TOPPADDING", (0, 0), (-1, -1), 3),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                    ]
                )
            )
            historia.extend(
                [
                    Paragraph("<b>Campanhas e metas</b>", negrito),
                    Spacer(1, 0.15 * cm),
                    tab_camp,
                    Spacer(1, 0.35 * cm),
                ]
            )

    historia.extend(
        [
            Spacer(1, 0.5 * cm),
            Paragraph(
                "Assinaturas da conferência financeira:",
                normal,
            ),
            Spacer(1, 1.2 * cm),
            Paragraph(
                "____________________________________ &nbsp;&nbsp;&nbsp; "
                "____________________________________",
                normal,
            ),
            Spacer(1, 0.15 * cm),
            Paragraph(
                "Coordenador(a) da Pastoral &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; "
                "Tesoureiro(a) / Conferência",
                peq,
            ),
        ]
    )

    def _rodape(canvas, documento) -> None:
        canvas.saveState()
        canvas.setFont(fontes["regular"], 7.5)
        canvas.setFillColor(COR_BORDO)
        canvas.drawString(1.5 * cm, 0.8 * cm, nome_pastoral)
        canvas.drawRightString(
            A4[0] - 1.5 * cm,
            0.8 * cm,
            f"Gerado em {datetime.now():%d/%m/%Y %H:%M} • página {documento.page}",
        )
        canvas.restoreState()

    doc.build(historia, onFirstPage=_rodape, onLaterPages=_rodape)
    return buffer.getvalue()


def gerar_pdf_checklist_vestes(
    escala: Mapping[str, Any],
    participacoes: Sequence[Mapping[str, Any]],
    coroinhas_por_id: Mapping[Any, Mapping[str, Any]],
    *,
    nome_pastoral: str = "Pastoral dos Coroinhas",
) -> bytes:
    """Checklist imprimível das vestes separadas por celebração."""
    if not participacoes:
        raise ValueError("Não há coroinhas nesta escala para montar o checklist.")
    dados = su.tamanhos_necessarios_escala(participacoes, coroinhas_por_id)
    fontes = _fontes()
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=1.5 * cm,
        rightMargin=1.5 * cm,
        topMargin=1.4 * cm,
        bottomMargin=1.4 * cm,
        title="Checklist de Vestes",
        author=nome_pastoral,
    )
    titulo = ParagraphStyle(
        "TituloChecklist",
        fontName=fontes["titulo"],
        fontSize=15,
        leading=19,
        textColor=COR_BORDO_ESCURO,
        alignment=1,
    )
    sub = ParagraphStyle(
        "SubChecklist",
        fontName=fontes["regular"],
        fontSize=10,
        leading=13,
        textColor=COR_BORDO,
        alignment=1,
    )
    normal = ParagraphStyle(
        "NormalChecklist",
        fontName=fontes["regular"],
        fontSize=9,
        leading=12,
        textColor=COR_TINTA,
    )
    negrito = ParagraphStyle(
        "NegritoChecklist",
        fontName=fontes["negrito"],
        fontSize=9.5,
        leading=12,
        textColor=COR_TINTA,
    )
    peq = ParagraphStyle(
        "PequenaChecklist",
        fontName=fontes["regular"],
        fontSize=8,
        leading=10.5,
        textColor=COR_TINTA,
    )

    data_txt = formatar_data_br(escala.get("data_missa"))
    dia = str(escala.get("dia_semana") or "").strip()
    capela = str(escala.get("capela") or "").strip()
    horario = str(escala.get("horario") or "").strip()
    tipo_celebracao = str(escala.get("tipo_celebracao") or "").strip()
    linha_local = " • ".join(p for p in (data_txt, dia, horario, capela) if p)
    if tipo_celebracao:
        linha_local += f" — {tipo_celebracao}"

    historia: list[Any] = [
        Paragraph(_escapar(nome_pastoral), sub),
        Paragraph("Checklist de Vestes da Celebração", titulo),
        Paragraph(_escapar(linha_local), sub),
        Spacer(1, 0.35 * cm),
    ]

    resumo_partes: list[str] = []
    for tipo in su.TIPOS_VESTE:
        contagem = dados["contagem"].get(tipo) or {}
        if contagem:
            itens_tipo = ", ".join(
                f"{tam}: {contagem[tam]}" for tam in su.TAMANHOS_ESTOQUE if contagem.get(tam)
            )
            resumo_partes.append(f"<b>{_escapar(tipo)}</b> — {_escapar(itens_tipo)}")
        if dados["proprias"].get(tipo):
            resumo_partes.append(
                f"<b>{_escapar(tipo)}</b> — {dados['proprias'][tipo]} própria(s)"
            )
    if resumo_partes:
        historia.append(
            Paragraph("<br/>".join(resumo_partes), negrito)
        )
        historia.append(Spacer(1, 0.2 * cm))
    if dados["sem_informacao"]:
        historia.append(
            Paragraph(
                "Sem tamanho cadastrado: " + _escapar(", ".join(dados["sem_informacao"])),
                peq,
            )
        )
        historia.append(Spacer(1, 0.15 * cm))

    cabecalho = ["Separar", "Coroinha", "Função", "Túnica", "Sobrepeliz", "Conferido"]
    linhas: list[list[Any]] = [[Paragraph(f"<b>{c}</b>", peq) for c in cabecalho]]
    for item in dados["itens"]:
        linhas.append(
            [
                Paragraph("[ &nbsp; ]", normal),
                Paragraph(_escapar(item["nome"]), normal),
                Paragraph(_escapar(item["funcao"]), peq),
                Paragraph(_escapar(item["tamanho_tunica"]), normal),
                Paragraph(_escapar(item["tamanho_sobrepeliz"]), normal),
                Paragraph("[ &nbsp; ]", normal),
            ]
        )
    tabela = Table(
        linhas,
        colWidths=[1.5 * cm, 5.0 * cm, 4.0 * cm, 1.8 * cm, 2.1 * cm, 2.4 * cm],
        repeatRows=1,
    )
    estilo = [
        ("BACKGROUND", (0, 0), (-1, 0), COR_BORDO),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#D8C9AE")),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]
    for indice in range(1, len(linhas)):
        if indice % 2 == 0:
            estilo.append(("BACKGROUND", (0, indice), (-1, indice), COR_ZEBRA))
    tabela.setStyle(TableStyle(estilo))
    historia.extend(
        [
            tabela,
            Spacer(1, 0.5 * cm),
            Paragraph(
                "Observações: ______________________________________________________________________",
                normal,
            ),
            Spacer(1, 0.9 * cm),
            Paragraph("Conferido por: ______________________________________", normal),
            Spacer(1, 0.2 * cm),
            Paragraph(
                "Devolução das vestes conferida por: ______________________________________",
                normal,
            ),
        ]
    )

    def _rodape(canvas, documento) -> None:
        canvas.saveState()
        canvas.setFont(fontes["regular"], 7.5)
        canvas.setFillColor(COR_BORDO)
        canvas.drawString(1.5 * cm, 0.8 * cm, f"{nome_pastoral} • Sacristia")
        canvas.drawRightString(
            A4[0] - 1.5 * cm, 0.8 * cm, f"página {documento.page}"
        )
        canvas.restoreState()

    doc.build(historia, onFirstPage=_rodape, onLaterPages=_rodape)
    return buffer.getvalue()
