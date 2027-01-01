# -*- coding: utf-8 -*-
"""Exportação do Ranking & Performance (CSV, PDF e mensagem para WhatsApp).

Módulo independente do Streamlit: recebe a lista de itens já produzida por
``database.obter_ranking_performance`` (SQLite ou Supabase) e gera os arquivos
para download/impressão e o texto pronto para o grupo dos pais.
"""

from __future__ import annotations

import csv
import html
import io
from datetime import date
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

BASE_DIR = Path(__file__).resolve().parent
PASTA_FONTES = BASE_DIR / "fonts"

COR_BORDO = colors.HexColor("#6B1F3A")
COR_BORDO_ESCURO = colors.HexColor("#4A1428")
COR_OURO = colors.HexColor("#C9A227")
COR_CREME = colors.HexColor("#FFF9EE")
COR_ZEBRA = colors.HexColor("#FBF4E8")
COR_TINTA = colors.HexColor("#3B2A20")

CABECALHOS_CSV: tuple[str, ...] = (
    "Posição",
    "Nome",
    "Cargo",
    "Missas Servidas",
    "Presentes",
    "Substituições",
    "Faltas",
    "Taxa de Assiduidade (%)",
    "Pontos Quiz",
    "Reuniões/Ensaios",
    "Medalhas",
    "Próxima Medalha",
)


@lru_cache(maxsize=1)
def _fontes() -> dict[str, str]:
    """Registra as fontes DejaVu do projeto (com fallback para as do PDF)."""
    candidatos = {
        "regular": ("RelatorioRankingRegular", "DejaVuSans.ttf", "Helvetica"),
        "negrito": ("RelatorioRankingNegrito", "DejaVuSans-Bold.ttf", "Helvetica-Bold"),
        "titulo": ("RelatorioRankingTitulo", "DejaVuSerif-Bold.ttf", "Times-Bold"),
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


def _formatar_taxa(valor: Any) -> str:
    try:
        numero = float(valor or 0)
    except (TypeError, ValueError):
        numero = 0.0
    return f"{numero:.1f}%".replace(".", ",")


def _texto_medalhas(item: Mapping[str, Any]) -> str:
    nomes: list[str] = []
    for medalha in item.get("medalhas") or []:
        if isinstance(medalha, Mapping):
            nome = str(medalha.get("nome") or medalha.get("id") or "").strip()
        else:
            nome = str(medalha or "").strip()
        if nome:
            nomes.append(nome)
    return ", ".join(nomes)


def _texto_proxima_medalha(item: Mapping[str, Any]) -> str:
    progresso = item.get("proxima_medalha")
    if not isinstance(progresso, Mapping):
        return ""
    nome = str(progresso.get("nome") or "").strip()
    if not nome:
        return ""
    return (
        f"{nome} ({int(progresso.get('atual') or 0)}/"
        f"{int(progresso.get('alvo') or 0)})"
    )


def _cargo_item(item: Mapping[str, Any], mapa_cargos: Mapping[int, str] | None) -> str:
    if mapa_cargos:
        try:
            cargo = mapa_cargos.get(int(item.get("coroinha_id") or 0))
        except (TypeError, ValueError):
            cargo = None
        if cargo:
            return str(cargo)
    return str(item.get("cargo") or "Coroinha")


def _posicao_item(item: Mapping[str, Any], posicao_lista: int) -> int:
    try:
        posicao = int(item.get("posicao_ranking") or 0)
    except (TypeError, ValueError):
        posicao = 0
    return posicao if posicao > 0 else posicao_lista


def _escapar_texto_pdf(texto: Any) -> str:
    """Escapa ``&``, ``<`` e ``>`` para o parser de Paragraph do ReportLab."""
    return html.escape(str(texto or ""), quote=False)


def _linhas_exportacao(
    ranking: Sequence[Mapping[str, Any]],
    mapa_cargos: Mapping[int, str] | None = None,
) -> list[list[str]]:
    linhas: list[list[str]] = []
    for posicao_lista, item in enumerate(ranking, start=1):
        posicao = _posicao_item(item, posicao_lista)
        linhas.append(
            [
                f"{posicao}º",
                str(item.get("nome") or ""),
                _cargo_item(item, mapa_cargos),
                str(int(item.get("serviu") or 0)),
                str(int(item.get("presentes") or 0)),
                str(int(item.get("substituicoes") or 0)),
                str(int(item.get("faltas") or 0)),
                _formatar_taxa(item.get("taxa_presenca")),
                str(int(item.get("pontos_quiz") or 0)),
                str(int(item.get("reunioes_presentes") or 0)),
                _texto_medalhas(item),
                _texto_proxima_medalha(item),
            ]
        )
    return linhas


def gerar_csv_ranking(
    ranking: Sequence[Mapping[str, Any]],
    mapa_cargos: Mapping[int, str] | None = None,
) -> bytes:
    """Gera o CSV do ranking (separador ``;``, UTF-8 com BOM para o Excel)."""
    if not ranking:
        raise ValueError("Não há dados de ranking para exportar.")
    saida = io.StringIO(newline="")
    escritor = csv.writer(saida, delimiter=";", lineterminator="\n")
    escritor.writerow(CABECALHOS_CSV)
    escritor.writerows(_linhas_exportacao(ranking, mapa_cargos))
    return ("\ufeff" + saida.getvalue()).encode("utf-8")


def gerar_pdf_ranking(
    ranking: Sequence[Mapping[str, Any]],
    titulo: str = "Ranking & Performance",
    subtitulo: str = "Todo o período",
    capela: str = "Capela São Sebastião",
    mapa_cargos: Mapping[int, str] | None = None,
) -> bytes:
    """Gera um relatório PDF em A4 paisagem com a tabela completa do ranking."""
    if not ranking:
        raise ValueError("Não há dados de ranking para exportar.")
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
        "TituloRanking",
        fontName=fontes["titulo"],
        fontSize=19,
        leading=22,
        textColor=COR_BORDO_ESCURO,
        alignment=1,
        spaceAfter=2,
    )
    estilo_subtitulo = ParagraphStyle(
        "SubtituloRanking",
        fontName=fontes["negrito"],
        fontSize=10.5,
        leading=13,
        textColor=COR_BORDO,
        alignment=1,
    )
    estilo_info = ParagraphStyle(
        "InfoRanking",
        fontName=fontes["regular"],
        fontSize=8,
        leading=10,
        textColor=colors.HexColor("#6F6258"),
        alignment=1,
        spaceBefore=2,
    )
    estilo_cabecalho = ParagraphStyle(
        "CabecalhoRanking",
        fontName=fontes["negrito"],
        fontSize=7.5,
        leading=9,
        textColor=colors.white,
        alignment=1,
    )
    estilo_celula = ParagraphStyle(
        "CelulaRanking",
        fontName=fontes["regular"],
        fontSize=7.2,
        leading=9,
        textColor=COR_TINTA,
    )
    estilo_numero = ParagraphStyle(
        "NumeroRanking",
        parent=estilo_celula,
        alignment=1,
    )

    elementos: list[Any] = [
        Paragraph(_escapar_texto_pdf(titulo), estilo_titulo),
        Paragraph(
            _escapar_texto_pdf(f"PASTORAL DOS COROINHAS • {capela}"),
            estilo_subtitulo,
        ),
        Paragraph(
            _escapar_texto_pdf(
                f"{subtitulo} • Emitido em {date.today().strftime('%d/%m/%Y')} • "
                f"{len(ranking)} pessoa(s)"
            ),
            estilo_info,
        ),
        Spacer(1, 0.35 * cm),
    ]

    cabecalhos = [
        "Pos.",
        "Nome",
        "Cargo",
        "Missas",
        "Subst.",
        "Faltas",
        "Assid.",
        "Quiz",
        "Reuniões",
        "Medalhas / Próxima",
    ]
    dados: list[list[Any]] = [
        [
            Paragraph(_escapar_texto_pdf(texto), estilo_cabecalho)
            for texto in cabecalhos
        ]
    ]
    for posicao_lista, item in enumerate(ranking, start=1):
        posicao = _posicao_item(item, posicao_lista)
        medalhas = _texto_medalhas(item)
        proxima = _texto_proxima_medalha(item)
        if medalhas and proxima:
            medalhas_texto = f"{medalhas} • Próxima: {proxima}"
        elif medalhas:
            medalhas_texto = medalhas
        elif proxima:
            medalhas_texto = f"Próxima: {proxima}"
        else:
            medalhas_texto = "—"
        dados.append(
            [
                Paragraph(f"{posicao}º", estilo_numero),
                Paragraph(
                    _escapar_texto_pdf(item.get("nome") or ""), estilo_celula
                ),
                Paragraph(
                    _escapar_texto_pdf(_cargo_item(item, mapa_cargos)),
                    estilo_celula,
                ),
                Paragraph(str(int(item.get("serviu") or 0)), estilo_numero),
                Paragraph(str(int(item.get("substituicoes") or 0)), estilo_numero),
                Paragraph(str(int(item.get("faltas") or 0)), estilo_numero),
                Paragraph(_formatar_taxa(item.get("taxa_presenca")), estilo_numero),
                Paragraph(str(int(item.get("pontos_quiz") or 0)), estilo_numero),
                Paragraph(
                    str(int(item.get("reunioes_presentes") or 0)), estilo_numero
                ),
                Paragraph(_escapar_texto_pdf(medalhas_texto or "—"), estilo_celula),
            ]
        )

    larguras = [
        1.05 * cm,
        5.6 * cm,
        2.55 * cm,
        1.35 * cm,
        1.35 * cm,
        1.25 * cm,
        1.45 * cm,
        1.15 * cm,
        1.65 * cm,
        6.4 * cm,
    ]
    tabela = Table(dados, colWidths=larguras, repeatRows=1)
    estilo_tabela = [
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
    tabela.setStyle(TableStyle(estilo_tabela))
    elementos.append(tabela)
    documento.build(elementos)
    return buffer.getvalue()


def montar_mensagem_ranking(
    ranking: Sequence[Mapping[str, Any]],
    titulo: str = "Ranking & Performance",
    subtitulo: str = "Todo o período",
    limite: int = 5,
) -> str:
    """Mensagem pronta para o grupo dos pais com os primeiros colocados."""
    if not ranking:
        raise ValueError("Não há dados de ranking para compartilhar.")
    destaques = [
        item for item in ranking if int(item.get("serviu") or 0) > 0
    ][: max(1, int(limite))]
    if not destaques:
        raise ValueError("Não há ranking com missas servidas para compartilhar.")
    medalhas = ("🥇", "🥈", "🥉", "🏅", "🏅")
    linhas = [
        f"🏆 *{str(titulo).upper()} — {str(subtitulo).upper()}*",
        "",
        "Com muita alegria, agradecemos a dedicação de todos os coroinhas e "
        "cerimoniários no serviço ao altar! 🙏",
        "",
        "✨ *Destaques do ranking:*",
    ]
    for posicao, item in enumerate(destaques):
        icone = medalhas[min(posicao, len(medalhas) - 1)]
        nome = str(item.get("nome") or "").strip()
        serviu = int(item.get("serviu") or 0)
        sufixo = "" if serviu == 1 else "s"
        taxa = _formatar_taxa(item.get("taxa_presenca"))
        linhas.append(
            f"{icone} {nome} — {serviu} missa{sufixo} servida{sufixo} "
            f"• {taxa} de assiduidade"
        )
    linhas.extend(
        [
            "",
            "Que Deus abençoe a todos! 🙌",
        ]
    )
    return "\n".join(linhas)
