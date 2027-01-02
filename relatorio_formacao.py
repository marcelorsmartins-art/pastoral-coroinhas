# -*- coding: utf-8 -*-
"""Materiais de estudo imprimíveis da aba Formação & Quiz.

Gera dois PDFs (ReportLab, A4) para imprimir ou compartilhar:

* **Guia de Formação resumido** — as 6 categorias e os 45 itens do guia;
* **Modo estudo** — as 82 perguntas do Quiz com alternativas, resposta correta
  e explicação, agrupadas pelos três níveis.

Módulo independente do Streamlit para ser testável diretamente.
"""

from __future__ import annotations

import html
import io
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable, Mapping

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

import formacao
from quiz_data import NIVEIS_QUIZ, PERGUNTAS

BASE_DIR = Path(__file__).resolve().parent
PASTA_FONTES = BASE_DIR / "fonts"

COR_BORDO = colors.HexColor("#6B1F3A")
COR_BORDO_ESCURO = colors.HexColor("#4A1428")
COR_OURO = colors.HexColor("#C9A227")
COR_TINTA = colors.HexColor("#3B2A20")
COR_SUAVE = colors.HexColor("#6F6258")
COR_VERDE = colors.HexColor("#2F7A3E")
COR_FUNDO_CLARO = colors.HexColor("#FFF9EE")


@lru_cache(maxsize=1)
def _fontes() -> dict[str, str]:
    """Registra as fontes DejaVu do projeto (com fallback para as do PDF)."""
    candidatos = {
        "regular": ("FormacaoRegular", "DejaVuSans.ttf", "Helvetica"),
        "negrito": ("FormacaoNegrito", "DejaVuSans-Bold.ttf", "Helvetica-Bold"),
        "titulo": ("FormacaoTitulo", "DejaVuSerif-Bold.ttf", "Times-Bold"),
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


def _estilos() -> dict[str, ParagraphStyle]:
    fontes = _fontes()
    return {
        "titulo": ParagraphStyle(
            "TituloFormacao",
            fontName=fontes["titulo"],
            fontSize=18,
            leading=22,
            textColor=COR_BORDO_ESCURO,
            alignment=1,
            spaceAfter=2,
        ),
        "subtitulo": ParagraphStyle(
            "SubtituloFormacao",
            fontName=fontes["negrito"],
            fontSize=9.5,
            leading=12,
            textColor=COR_BORDO,
            alignment=1,
        ),
        "info": ParagraphStyle(
            "InfoFormacao",
            fontName=fontes["regular"],
            fontSize=8,
            leading=10,
            textColor=COR_SUAVE,
            alignment=1,
            spaceBefore=2,
        ),
        "secao": ParagraphStyle(
            "SecaoFormacao",
            fontName=fontes["titulo"],
            fontSize=13.5,
            leading=16,
            textColor=COR_BORDO_ESCURO,
            spaceBefore=10,
            spaceAfter=5,
        ),
        "subsecao": ParagraphStyle(
            "SubsecaoFormacao",
            fontName=fontes["negrito"],
            fontSize=10.5,
            leading=13,
            textColor=COR_BORDO,
            spaceBefore=8,
            spaceAfter=3,
        ),
        "item": ParagraphStyle(
            "ItemFormacao",
            fontName=fontes["regular"],
            fontSize=8.6,
            leading=11,
            textColor=COR_TINTA,
            spaceAfter=3,
            leftIndent=8,
        ),
        "pergunta": ParagraphStyle(
            "PerguntaFormacao",
            fontName=fontes["negrito"],
            fontSize=9,
            leading=11.5,
            textColor=COR_BORDO_ESCURO,
            spaceBefore=5,
            spaceAfter=2,
        ),
        "alternativa": ParagraphStyle(
            "AlternativaFormacao",
            fontName=fontes["regular"],
            fontSize=8.4,
            leading=10.5,
            textColor=COR_TINTA,
            leftIndent=12,
        ),
        "correta": ParagraphStyle(
            "CorretaFormacao",
            fontName=fontes["negrito"],
            fontSize=8.4,
            leading=10.5,
            textColor=COR_VERDE,
            leftIndent=12,
        ),
        "explicacao": ParagraphStyle(
            "ExplicacaoFormacao",
            fontName=fontes["regular"],
            fontSize=8,
            leading=10,
            textColor=COR_SUAVE,
            leftIndent=12,
            spaceBefore=1,
            spaceAfter=2,
        ),
    }


def _cabecalho(
    estilos: Mapping[str, ParagraphStyle],
    titulo: str,
    subtitulo: str,
    capela: str,
) -> list[Any]:
    return [
        Paragraph(_escapar(titulo), estilos["titulo"]),
        Paragraph(
            _escapar(f"PASTORAL DOS COROINHAS • {capela}"),
            estilos["subtitulo"],
        ),
        Paragraph(
            _escapar(
                f"{subtitulo} • Emitido em {date.today().strftime('%d/%m/%Y')}"
            ),
            estilos["info"],
        ),
        Spacer(1, 0.35 * cm),
    ]


def gerar_pdf_guia_resumido(
    capela: str = "Capela São Sebastião",
) -> bytes:
    """Gera o PDF do Guia de Formação resumido (6 categorias, 45 itens)."""
    estilos = _estilos()
    buffer = io.BytesIO()
    documento = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=1.5 * cm,
        rightMargin=1.5 * cm,
        topMargin=1.2 * cm,
        bottomMargin=1.2 * cm,
        title="Guia de Formação Litúrgica — Resumo",
        author="Pastoral dos Coroinhas",
    )
    total_itens = sum(len(c["itens"]) for c in formacao.CATEGORIAS_GUIA)
    elementos: list[Any] = _cabecalho(
        estilos,
        "Guia de Formação Litúrgica — Resumo",
        f"{len(formacao.CATEGORIAS_GUIA)} categorias • {total_itens} itens para estudar e imprimir",
        capela,
    )
    for numero, categoria in enumerate(formacao.CATEGORIAS_GUIA, start=1):
        elementos.append(
            Paragraph(
                _escapar(f"{numero}. {categoria['titulo']}"),
                estilos["secao"],
            )
        )
        for item in categoria["itens"]:
            extras: list[str] = []
            if item.get("quando"):
                extras.append(str(item["quando"]))
            cabeca = (
                f"<b>{_escapar(item['nome'])}</b>"
                + (f" — {_escapar(' • '.join(extras))}" if extras else "")
            )
            elementos.append(
                Paragraph(
                    f"{cabeca}<br/>{_escapar(item.get('descricao') or '')}",
                    estilos["item"],
                )
            )
    documento.build(elementos)
    return buffer.getvalue()


def _agrupar_perguntas_por_nivel(
    perguntas: Iterable[Mapping[str, Any]],
) -> list[tuple[str, list[Mapping[str, Any]]]]:
    """Agrupa as perguntas pelos níveis oficiais, sem perder as sem nível."""
    banco = list(perguntas)
    niveis = list(NIVEIS_QUIZ)
    for pergunta in banco:
        nivel = str(pergunta.get("nivel") or "").strip()
        if nivel and nivel not in niveis:
            niveis.append(nivel)
    grupos: list[tuple[str, list[Mapping[str, Any]]]] = []
    for nivel in niveis:
        do_nivel = [
            p for p in banco if str(p.get("nivel") or "").strip() == nivel
        ]
        if do_nivel:
            grupos.append((nivel, do_nivel))
    sem_nivel = [
        p for p in banco if not str(p.get("nivel") or "").strip()
    ]
    if sem_nivel:
        grupos.append(("Outras perguntas", sem_nivel))
    return grupos


def gerar_pdf_modo_estudo(
    capela: str = "Capela São Sebastião",
    perguntas: Iterable[Mapping[str, Any]] | None = None,
) -> bytes:
    """Gera o PDF "modo estudo" com as 82 perguntas, respostas e explicações."""
    estilos = _estilos()
    banco = list(PERGUNTAS if perguntas is None else perguntas)
    buffer = io.BytesIO()
    documento = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=1.5 * cm,
        rightMargin=1.5 * cm,
        topMargin=1.2 * cm,
        bottomMargin=1.2 * cm,
        title="Modo Estudo — Quiz dos Coroinhas",
        author="Pastoral dos Coroinhas",
    )
    elementos: list[Any] = _cabecalho(
        estilos,
        "Modo Estudo — Quiz dos Coroinhas",
        f"{len(banco)} perguntas com respostas e explicações para estudar em casa",
        capela,
    )
    letras = "ABCD"
    numero_global = 0
    grupos = _agrupar_perguntas_por_nivel(banco)
    for titulo_grupo, do_nivel in grupos:
        elementos.append(
            Paragraph(_escapar(titulo_grupo), estilos["secao"])
        )
        for pergunta in do_nivel:
            numero_global += 1
            elementos.append(
                Paragraph(
                    _escapar(f"{numero_global}. {pergunta.get('pergunta')}"),
                    estilos["pergunta"],
                )
            )
            alternativas = list(pergunta.get("alternativas") or [])
            try:
                correta = int(pergunta.get("correta"))
            except (TypeError, ValueError):
                correta = -1
            for indice, alternativa in enumerate(alternativas):
                letra = letras[indice] if indice < len(letras) else str(indice + 1)
                estilo = estilos["correta"] if indice == correta else estilos["alternativa"]
                sufixo = "  ✅ (resposta correta)" if indice == correta else ""
                elementos.append(
                    Paragraph(
                        _escapar(f"{letra}) {alternativa}{sufixo}"),
                        estilo,
                    )
                )
            explicacao = str(pergunta.get("explicacao") or "").strip()
            if explicacao:
                elementos.append(
                    Paragraph(
                        _escapar(f"💡 {explicacao}"),
                        estilos["explicacao"],
                    )
                )
    documento.build(elementos)
    return buffer.getvalue()


__all__ = ["gerar_pdf_guia_resumido", "gerar_pdf_modo_estudo"]
