# -*- coding: utf-8 -*-
"""Painel de progresso do Álbum de Figurinhas da Pastoral.

Reúne todos os coroinhas/cerimoniários ativos, calcula as figurinhas
conquistadas, a próxima figurinha de cada um e o total coletivo da pastoral,
e exporta o painel em CSV (separador ``;``, UTF-8 com BOM) e PDF (A4
paisagem) para a coordenação acompanhar e compartilhar.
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

import album_figurinhas as album

BASE_DIR = Path(__file__).resolve().parent
PASTA_FONTES = BASE_DIR / "fonts"

COR_BORDO = colors.HexColor("#6B1F3A")
COR_BORDO_ESCURO = colors.HexColor("#4A1428")
COR_OURO = colors.HexColor("#C9A227")
COR_ZEBRA = colors.HexColor("#FBF4E8")
COR_TINTA = colors.HexColor("#3B2A20")
COR_SUAVE = colors.HexColor("#6F6258")

CABECALHOS_CSV: tuple[str, ...] = (
    "Nome",
    "Cargo",
    "Figurinhas Conquistadas",
    "Total de Figurinhas",
    "Percentual (%)",
    "Próxima Figurinha",
    "Critério da Próxima",
    "Falta para a Próxima",
)

_PREFIXOS_FORMULA = ("=", "+", "-", "@", "\t", "\r")


@lru_cache(maxsize=1)
def _fontes() -> dict[str, str]:
    """Registra as fontes DejaVu do projeto (com fallback para as do PDF)."""
    candidatos = {
        "regular": ("RelatorioAlbumRegular", "DejaVuSans.ttf", "Helvetica"),
        "negrito": ("RelatorioAlbumNegrito", "DejaVuSans-Bold.ttf", "Helvetica-Bold"),
        "titulo": ("RelatorioAlbumTitulo", "DejaVuSerif-Bold.ttf", "Times-Bold"),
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
    return html.escape(str(texto or ""), quote=False)


def _celula_csv(valor: Any) -> str:
    """Neutraliza células que o Excel/Calc interpretaria como fórmula."""
    texto = "" if valor is None else str(valor)
    sem_espacos = texto.lstrip()
    if texto and (
        texto[0] in _PREFIXOS_FORMULA
        or (sem_espacos and sem_espacos[0] in ("=", "+", "-", "@"))
    ):
        return "'" + texto
    return texto


def _metricas_do_coroinha(
    coroinha: Mapping[str, Any], ranking_map: Mapping[int, Mapping[str, Any]]
) -> dict[str, int]:
    cid = int(coroinha.get("id") or 0)
    base = ranking_map.get(cid, {})
    return album.normalizar_metricas(
        {
            "serviu": base.get("serviu", 0),
            "substituicoes": base.get("substituicoes", 0),
            "reunioes_presentes": base.get("reunioes_presentes", 0),
            "pontos_quiz": base.get(
                "pontos_quiz", coroinha.get("pontos_quiz", 0)
            ),
        }
    )


def montar_painel_album(
    coroinhas: Sequence[Mapping[str, Any]],
    ranking_map: Mapping[int, Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    """Monta o painel coletivo do álbum (resumo + uma linha por coroinha).

    ``coroinhas`` deve conter os coroinhas/cerimoniários ativos. ``ranking_map``
    é o dicionário ``{coroinha_id: item_do_ranking}`` usado para as métricas.
    """
    ranking = ranking_map or {}
    linhas: list[dict[str, Any]] = []
    ordenados = sorted(
        list(coroinhas or []),
        key=lambda c: (str(c.get("nome") or "").casefold(), int(c.get("id") or 0)),
    )
    for coroinha in ordenados:
        cid = int(coroinha.get("id") or 0)
        metricas = _metricas_do_coroinha(coroinha, ranking)
        avaliadas = album.avaliar_figurinhas(metricas)
        resumo = album.resumo_album(metricas)
        proxima = album.proxima_figurinha(avaliadas)
        completa = proxima is None
        linhas.append(
            {
                "id": cid,
                "nome": str(coroinha.get("nome") or f"ID {cid}"),
                "cargo": str(coroinha.get("cargo") or "Coroinha"),
                "conquistadas": int(resumo["desbloqueadas"]),
                "total": int(resumo["total"]),
                "faltam": int(resumo["faltam"]),
                "percentual": float(resumo["percentual"]),
                "completo": completa,
                "proxima_numero": None if completa else int(proxima["numero"]),
                "proxima_titulo": None if completa else str(proxima["titulo"]),
                "proxima_criterio": None if completa else str(proxima["criterio"]),
                "proxima_falta": None if completa else str(proxima["texto_falta"]),
            }
        )

    total_figurinhas = sum(linha["conquistadas"] for linha in linhas)
    total_possivel = sum(linha["total"] for linha in linhas)
    percentual_coletivo = (
        round(total_figurinhas / total_possivel * 100, 1)
        if total_possivel
        else 0.0
    )
    return {
        "total_coroinhas": len(linhas),
        "total_figurinhas": total_figurinhas,
        "total_possivel": total_possivel,
        "percentual_coletivo": percentual_coletivo,
        "completos": sum(1 for linha in linhas if linha["completo"]),
        "com_proxima": sum(1 for linha in linhas if not linha["completo"]),
        "linhas": linhas,
    }


def _linha_csv(linha: Mapping[str, Any]) -> list[str]:
    if linha.get("completo"):
        proxima = "Álbum completo"
        criterio = ""
        falta = ""
    else:
        proxima = f"{linha.get('proxima_numero')}. {linha.get('proxima_titulo')}"
        criterio = str(linha.get("proxima_criterio") or "")
        falta = str(linha.get("proxima_falta") or "")
    return [
        str(linha.get("nome") or ""),
        str(linha.get("cargo") or "Coroinha"),
        str(linha.get("conquistadas") or 0),
        str(linha.get("total") or 0),
        f"{float(linha.get('percentual') or 0):.1f}",
        proxima,
        criterio,
        falta,
    ]


def gerar_csv_painel_album(
    coroinhas: Sequence[Mapping[str, Any]] | Mapping[str, Any],
    ranking_map: Mapping[int, Mapping[str, Any]] | None = None,
) -> bytes:
    """Gera o CSV do painel do álbum (aceita o painel já montado ou a lista)."""
    if isinstance(coroinhas, Mapping) and "linhas" in coroinhas:
        linhas = list(coroinhas.get("linhas") or [])
    else:
        linhas = montar_painel_album(coroinhas, ranking_map)["linhas"]
    if not linhas:
        raise ValueError("Não há coroinhas ativos para exportar o painel do álbum.")
    saida = io.StringIO(newline="")
    escritor = csv.writer(saida, delimiter=";", lineterminator="\n")
    escritor.writerow(CABECALHOS_CSV)
    for linha in linhas:
        escritor.writerow([_celula_csv(valor) for valor in _linha_csv(linha)])
    return ("\ufeff" + saida.getvalue()).encode("utf-8")


def gerar_pdf_painel_album(
    coroinhas: Sequence[Mapping[str, Any]] | Mapping[str, Any],
    ranking_map: Mapping[int, Mapping[str, Any]] | None = None,
    capela: str = "Capela São Sebastião",
) -> bytes:
    """Gera o PDF A4 paisagem do painel de progresso do álbum."""
    if isinstance(coroinhas, Mapping) and "linhas" in coroinhas:
        painel = dict(coroinhas)
    else:
        painel = montar_painel_album(coroinhas, ranking_map)
    linhas = list(painel.get("linhas") or [])
    if not linhas:
        raise ValueError("Não há coroinhas ativos para exportar o painel do álbum.")

    fontes = _fontes()
    buffer = io.BytesIO()
    documento = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        leftMargin=1.1 * cm,
        rightMargin=1.1 * cm,
        topMargin=1.0 * cm,
        bottomMargin=1.0 * cm,
        title="Painel de Progresso do Álbum",
        author="Pastoral dos Coroinhas",
    )
    estilo_titulo = ParagraphStyle(
        "TituloAlbum",
        fontName=fontes["titulo"],
        fontSize=18,
        leading=21,
        textColor=COR_BORDO_ESCURO,
        alignment=1,
        spaceAfter=2,
    )
    estilo_subtitulo = ParagraphStyle(
        "SubtituloAlbum",
        fontName=fontes["negrito"],
        fontSize=10,
        leading=13,
        textColor=COR_BORDO,
        alignment=1,
    )
    estilo_info = ParagraphStyle(
        "InfoAlbum",
        fontName=fontes["regular"],
        fontSize=8.5,
        leading=11,
        textColor=COR_SUAVE,
        alignment=1,
        spaceBefore=2,
    )
    estilo_cabecalho = ParagraphStyle(
        "CabecalhoAlbum",
        fontName=fontes["negrito"],
        fontSize=7.5,
        leading=9.5,
        textColor=colors.white,
        alignment=1,
    )
    estilo_celula = ParagraphStyle(
        "CelulaAlbum",
        fontName=fontes["regular"],
        fontSize=7.6,
        leading=9.8,
        textColor=COR_TINTA,
    )
    estilo_centro = ParagraphStyle(
        "CentroAlbum",
        parent=estilo_celula,
        alignment=1,
    )

    elementos: list[Any] = [
        Paragraph(_escapar("Painel de Progresso do Álbum"), estilo_titulo),
        Paragraph(
            _escapar(f"PASTORAL DOS COROINHAS • {capela}"),
            estilo_subtitulo,
        ),
        Paragraph(
            _escapar(
                "Total coletivo: "
                f"{painel.get('total_figurinhas', 0)} de "
                f"{painel.get('total_possivel', 0)} figurinhas possíveis "
                f"({float(painel.get('percentual_coletivo') or 0):.1f}%) • "
                f"{painel.get('total_coroinhas', 0)} coroinha(s)/cerimoniário(s) "
                f"• {painel.get('completos', 0)} álbum(ns) completo(s) • "
                f"Emitido em {date.today().strftime('%d/%m/%Y')}"
            ),
            estilo_info,
        ),
        Spacer(1, 0.35 * cm),
    ]

    cabecalhos = [
        "Nome",
        "Cargo",
        "Conquistadas",
        "Próxima figurinha",
        "Critério",
        "Falta",
    ]
    dados: list[list[Any]] = [
        [Paragraph(_escapar(cab), estilo_cabecalho) for cab in cabecalhos]
    ]
    for linha in linhas:
        if linha.get("completo"):
            proxima = "Álbum completo 🎉"
            criterio = "—"
            falta = "—"
        else:
            proxima = f"{linha.get('proxima_numero')}. {linha.get('proxima_titulo')}"
            criterio = str(linha.get("proxima_criterio") or "—")
            falta = str(linha.get("proxima_falta") or "—")
        conquistadas = (
            f"{linha.get('conquistadas', 0)}/{linha.get('total', 0)} "
            f"({float(linha.get('percentual') or 0):.1f}%)"
        )
        dados.append(
            [
                Paragraph(_escapar(linha.get("nome") or ""), estilo_celula),
                Paragraph(_escapar(linha.get("cargo") or ""), estilo_celula),
                Paragraph(_escapar(conquistadas), estilo_centro),
                Paragraph(_escapar(proxima), estilo_celula),
                Paragraph(_escapar(criterio), estilo_celula),
                Paragraph(_escapar(falta), estilo_centro),
            ]
        )

    larguras = [
        6.2 * cm,
        3.1 * cm,
        3.2 * cm,
        5.6 * cm,
        3.7 * cm,
        3.3 * cm,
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


__all__ = [
    "CABECALHOS_CSV",
    "gerar_csv_painel_album",
    "gerar_pdf_painel_album",
    "montar_painel_album",
]
