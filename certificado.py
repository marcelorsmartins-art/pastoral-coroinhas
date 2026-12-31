# -*- coding: utf-8 -*-
"""Geração do Certificado de Participação / Dedicação em PDF (ReportLab).

O certificado é uma página A4 em paisagem, com borda litúrgica, foto/avatar
circular do coroinha, nome da capela, nome completo, total de missas servidas,
medalhas conquistadas e linhas para assinatura do Pároco e dos Coordenadores
da Pastoral.
"""

from __future__ import annotations

import io
import math
import re
import unicodedata
import zipfile
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas as pdfcanvas

import birthday_card as bc
import conquistas

BASE_DIR = Path(__file__).resolve().parent
PASTA_FONTES = BASE_DIR / "fonts"

# Tipos canônicos dos brasões vetoriais das medalhas do certificado.
TIPOS_ICONES_MEDALHAS: tuple[str, ...] = (
    "10_missas",
    "25_missas",
    "anjo_guarda",
    "assiduo",
    "aplicado",
)

# Nome exibido da medalha -> tipo do brasão desenhado com Pillow.
ICONES_MEDALHAS: dict[str, str] = {
    "10 Missas Servidas": "10_missas",
    "25 Missas Servidas": "25_missas",
    "Anjo da Guarda": "anjo_guarda",
    "100% Assíduo": "assiduo",
    "Coroinha Aplicado": "aplicado",
}

CAPELA_PADRAO = "Capela São Sebastião"
TAMANHO_PAGINA = landscape(A4)  # 841,89 x 595,28 pt

CREME = HexColor("#FFF9EE")
BORDO = HexColor("#6B1F3A")
BORDO_ESCURO = HexColor("#4A1428")
OURO = HexColor("#C9A227")
OURO_ESCURO = HexColor("#8A6A12")
OURO_CLARO = HexColor("#F6E7BC")
TINTA = HexColor("#3B2A20")
CINZA = HexColor("#6F6258")

# Modelos visuais disponíveis para o certificado. A chave é salva/transmitida
# para a geração do PDF; o valor é o rótulo exibido no seletor da interface.
MODELOS_CERTIFICADO: dict[str, str] = {
    "classico": "Clássico Litúrgico (Bordô e Dourado)",
    "azul_mariano": "Solene Azul Mariano",
    "festa_padroeiro": "Festa do Padroeiro (Verde e Ouro)",
    "vermelho_martir": "Festa do Padroeiro Mártir (Vermelho e Ouro)",
}
MODELO_PADRAO = "classico"

# Posições da logo/brasão da paróquia no certificado (rótulos exibidos na
# interface e aceitos pelo gerador de PDF).
LOGO_TOPO_CENTRALIZADO = "Topo Centralizado (Acima do Título)"
LOGO_CANTO_ESQUERDO = "Canto Superior Esquerdo"
LOGO_CANTO_DIREITO = "Canto Superior Direito"
LOGO_RODAPE_CENTRALIZADO = "Rodapé Centralizado (Acima da Data)"
POSICOES_LOGO_CERTIFICADO: tuple[str, ...] = (
    LOGO_TOPO_CENTRALIZADO,
    LOGO_CANTO_ESQUERDO,
    LOGO_CANTO_DIREITO,
    LOGO_RODAPE_CENTRALIZADO,
)
POSICAO_LOGO_PADRAO = LOGO_TOPO_CENTRALIZADO
LOGO_TAMANHO_MIN = 35.0
LOGO_TAMANHO_MAX = 140.0
LOGO_TAMANHO_PADRAO = 75.0
LOGO_AJUSTE_MIN = -30.0
LOGO_AJUSTE_MAX = 30.0
LOGO_AJUSTE_PADRAO = 0.0

# Medidas da foto circular do coroinha no corpo do certificado.
FOTO_RAIO_PT = 105.0  # diâmetro de 210 pt
FOTO_MARGEM_ESQUERDA_PT = 75.0  # borda esquerda da foto (x = 75 pt)
CX_TEXTO_CERTIFICADO_PT = 545.0
LARGURA_TEXTO_CERTIFICADO_PT = 470.0

_ALIASES_POSICAO_LOGO: dict[str, str] = {
    "topo_centralizado": LOGO_TOPO_CENTRALIZADO,
    "topo centralizado": LOGO_TOPO_CENTRALIZADO,
    "canto_superior_esquerdo": LOGO_CANTO_ESQUERDO,
    "canto superior esquerdo": LOGO_CANTO_ESQUERDO,
    "topo_esquerdo": LOGO_CANTO_ESQUERDO,
    "canto_superior_direito": LOGO_CANTO_DIREITO,
    "canto superior direito": LOGO_CANTO_DIREITO,
    "topo_direito": LOGO_CANTO_DIREITO,
    "rodape_centralizado": LOGO_RODAPE_CENTRALIZADO,
    "rodapé_centralizado": LOGO_RODAPE_CENTRALIZADO,
    "rodape": LOGO_RODAPE_CENTRALIZADO,
    "rodapé": LOGO_RODAPE_CENTRALIZADO,
}

_PALETAS: dict[str, dict[str, Any]] = {
    "classico": {
        "fundo": CREME,
        "fundo_rgb": (255, 249, 238),
        "primaria": BORDO,
        "primaria_escura": BORDO_ESCURO,
        "ouro": OURO,
        "ouro_escuro": OURO_ESCURO,
        "ouro_claro": OURO_CLARO,
        "tinta": TINTA,
        "cinza": CINZA,
    },
    "azul_mariano": {
        "fundo": HexColor("#F5F8FE"),
        "fundo_rgb": (245, 248, 254),
        "primaria": HexColor("#1D3D73"),
        "primaria_escura": HexColor("#102444"),
        "ouro": HexColor("#C9A227"),
        "ouro_escuro": HexColor("#7E6210"),
        "ouro_claro": HexColor("#F4E8C4"),
        "tinta": HexColor("#2A3342"),
        "cinza": HexColor("#5F6B7A"),
    },
    "festa_padroeiro": {
        "fundo": HexColor("#F6FAF2"),
        "fundo_rgb": (246, 250, 242),
        "primaria": HexColor("#2E6B3E"),
        "primaria_escura": HexColor("#1B4426"),
        "ouro": HexColor("#C9971C"),
        "ouro_escuro": HexColor("#7D5C0D"),
        "ouro_claro": HexColor("#F5EBCB"),
        "tinta": HexColor("#2D332A"),
        "cinza": HexColor("#626A5D"),
    },
    "vermelho_martir": {
        "fundo": HexColor("#FFF7F4"),
        "fundo_rgb": (255, 247, 244),
        "primaria": HexColor("#8E1B1B"),
        "primaria_escura": HexColor("#5B0F0F"),
        "ouro": HexColor("#C9A227"),
        "ouro_escuro": HexColor("#7E6210"),
        "ouro_claro": HexColor("#F6E4C2"),
        "tinta": HexColor("#3A2929"),
        "cinza": HexColor("#75605F"),
    },
}

_MESES = (
    "janeiro", "fevereiro", "março", "abril", "maio", "junho",
    "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
)


@lru_cache(maxsize=1)
def _fontes() -> dict[str, str]:
    """Registra as fontes DejaVu do projeto (com fallback para as do PDF)."""
    candidatos = {
        "regular": ("CertificadoRegular", "DejaVuSans.ttf", "Helvetica"),
        "negrito": ("CertificadoNegrito", "DejaVuSans-Bold.ttf", "Helvetica-Bold"),
        "titulo": ("CertificadoTitulo", "DejaVuSerif-Bold.ttf", "Times-Bold"),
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


def _obter_paleta(modelo: Any) -> dict[str, Any]:
    """Devolve a paleta do modelo informado (ou do modelo padrão)."""
    chave = str(modelo or MODELO_PADRAO).strip()
    if chave in _PALETAS:
        return _PALETAS[chave]
    for codigo, rotulo in MODELOS_CERTIFICADO.items():
        if chave.casefold() == rotulo.casefold():
            return _PALETAS[codigo]
    return _PALETAS[MODELO_PADRAO]


# ---------------------------------------------------------------------------
# Brasões vetoriais das medalhas (desenhados com Pillow)
# ---------------------------------------------------------------------------

_LADO_MEDALHA = 256
_SS_MEDALHA = 4
_LADO_MEDALHA_INTERNO = _LADO_MEDALHA * _SS_MEDALHA


def _px(valor: float) -> int:
    """Converte coordenada do desenho (256 px) para a tela supersampleada."""
    return int(round(valor * _SS_MEDALHA))


def _box(cx: float, cy: float, rx: float, ry: float | None = None) -> tuple[int, int, int, int]:
    ry = rx if ry is None else ry
    return (
        _px(cx - rx),
        _px(cy - ry),
        _px(cx + rx),
        _px(cy + ry),
    )


def _cor_parada(paradas: tuple[tuple[float, tuple[int, ...]], ...], t: float) -> tuple[int, int, int, int]:
    t = max(0.0, min(1.0, t))
    for indice in range(len(paradas) - 1):
        pos0, cor0 = paradas[indice]
        pos1, cor1 = paradas[indice + 1]
        if t <= pos1:
            fator = 0.0 if pos1 == pos0 else (t - pos0) / (pos1 - pos0)
            return tuple(  # type: ignore[return-value]
                int(round(a + (b - a) * fator)) for a, b in zip(cor0, cor1)
            )
    return paradas[-1][1]  # type: ignore[return-value]


@lru_cache(maxsize=32)
def _gradiente_medalha(
    lado: int,
    paradas: tuple[tuple[float, tuple[int, ...]], ...],
    tipo: str = "linear",
    angulo: float = 45.0,
) -> Image.Image:
    """Gera um gradiente RGBA suave (linear ou radial)."""
    n = 144
    pequena = Image.new("RGBA", (n, n))
    pixels = pequena.load()
    rad = math.radians(angulo)
    dir_x, dir_y = math.cos(rad), math.sin(rad)
    meia = 0.5 * (abs(dir_x) + abs(dir_y)) or 1.0
    for y in range(n):
        fy = (y + 0.5) / n
        for x in range(n):
            fx = (x + 0.5) / n
            if tipo == "radial":
                dx = fx - 0.38
                dy = fy - 0.34
                t = min(1.0, math.hypot(dx, dy) / 0.78)
            else:
                u = fx - 0.5
                v = fy - 0.5
                t = (u * dir_x + v * dir_y) / meia * 0.5 + 0.5
            pixels[x, y] = _cor_parada(paradas, t)
    return pequena.resize((lado, lado), Image.Resampling.BICUBIC)


_PARADAS_OURO = (
    (0.00, (255, 250, 224, 255)),
    (0.14, (252, 228, 151, 255)),
    (0.32, (224, 184, 74, 255)),
    (0.50, (176, 128, 26, 255)),
    (0.66, (230, 191, 83, 255)),
    (0.80, (255, 240, 171, 255)),
    (0.90, (214, 171, 58, 255)),
    (1.00, (136, 96, 14, 255)),
)
_PARADAS_BORDO_RADIAL = (
    (0.00, (163, 43, 72, 255)),
    (0.42, (119, 26, 52, 255)),
    (0.78, (78, 14, 35, 255)),
    (1.00, (46, 7, 20, 255)),
)
_PARADAS_AZUL_RADIAL = (
    (0.00, (228, 246, 255, 255)),
    (0.32, (158, 214, 255, 255)),
    (0.68, (74, 147, 220, 255)),
    (1.00, (26, 78, 154, 255)),
)
_PARADAS_OURO_RADIAL = (
    (0.00, (255, 251, 228, 255)),
    (0.35, (250, 224, 148, 255)),
    (0.70, (212, 166, 52, 255)),
    (1.00, (140, 100, 18, 255)),
)
_PARADAS_FITA = (
    (0.00, (178, 44, 70, 255)),
    (0.45, (124, 24, 50, 255)),
    (1.00, (72, 12, 32, 255)),
)
_PARADAS_ESTRELA = (
    (0.00, (255, 255, 250, 255)),
    (0.45, (255, 246, 198, 255)),
    (1.00, (245, 196, 66, 255)),
)
_PARADAS_PAGINA = (
    (0.00, (255, 254, 246, 255)),
    (0.55, (250, 241, 214, 255)),
    (1.00, (224, 205, 158, 255)),
)


def _grad_ouro(lado: int = _LADO_MEDALHA_INTERNO) -> Image.Image:
    return _gradiente_medalha(lado, _PARADAS_OURO, "linear", 45.0)


def _grad_bordo(lado: int = _LADO_MEDALHA_INTERNO) -> Image.Image:
    return _gradiente_medalha(lado, _PARADAS_BORDO_RADIAL, "radial")


def _grad_azul(lado: int = _LADO_MEDALHA_INTERNO) -> Image.Image:
    return _gradiente_medalha(lado, _PARADAS_AZUL_RADIAL, "radial")


def _grad_ouro_radial(lado: int = _LADO_MEDALHA_INTERNO) -> Image.Image:
    return _gradiente_medalha(lado, _PARADAS_OURO_RADIAL, "radial")


def _grad_fita(lado: int = _LADO_MEDALHA_INTERNO) -> Image.Image:
    return _gradiente_medalha(lado, _PARADAS_FITA, "linear", 90.0)


def _grad_estrela(lado: int = _LADO_MEDALHA_INTERNO) -> Image.Image:
    return _gradiente_medalha(lado, _PARADAS_ESTRELA, "linear", 90.0)


def _grad_pagina(lado: int = _LADO_MEDALHA_INTERNO) -> Image.Image:
    return _gradiente_medalha(lado, _PARADAS_PAGINA, "linear", 90.0)


@lru_cache(maxsize=64)
def _fonte_medalha(nome_arquivo: str, tamanho_px: int) -> ImageFont.FreeTypeFont:
    caminho = PASTA_FONTES / nome_arquivo
    if not caminho.is_file():
        caminho = PASTA_FONTES / (
            "DejaVuSans-Bold.ttf" if "Bold" in nome_arquivo else "DejaVuSans.ttf"
        )
    try:
        return ImageFont.truetype(str(caminho), int(tamanho_px))
    except Exception:
        return ImageFont.load_default()  # type: ignore[return-value]


def _mascara_poligono(pontos: list[tuple[float, float]]) -> Image.Image:
    mascara = Image.new("L", (_LADO_MEDALHA_INTERNO, _LADO_MEDALHA_INTERNO), 0)
    desenho = ImageDraw.Draw(mascara)
    desenho.polygon([(_px(x), _px(y)) for x, y in pontos], fill=255)
    return mascara


def _mascara_circulo(cx: float, cy: float, raio: float) -> Image.Image:
    mascara = Image.new("L", (_LADO_MEDALHA_INTERNO, _LADO_MEDALHA_INTERNO), 0)
    ImageDraw.Draw(mascara).ellipse(_box(cx, cy, raio), fill=255)
    return mascara


def _pintar_poligono(
    base: Image.Image,
    pontos: list[tuple[float, float]],
    gradiente: Image.Image,
    contorno: tuple[int, int, int, int] | None = None,
    largura_contorno: float = 2.0,
) -> None:
    base.paste(gradiente, (0, 0), _mascara_poligono(pontos))
    if contorno is not None:
        desenho = ImageDraw.Draw(base)
        pts = [(_px(x), _px(y)) for x, y in pontos]
        desenho.line(
            pts + [pts[0]],
            fill=contorno,
            width=_px(largura_contorno),
            joint="curve",
        )


def _pintar_circulo(
    base: Image.Image,
    cx: float,
    cy: float,
    raio: float,
    gradiente: Image.Image,
    contorno: tuple[int, int, int, int] | None = None,
    largura_contorno: float = 2.0,
) -> None:
    base.paste(gradiente, (0, 0), _mascara_circulo(cx, cy, raio))
    if contorno is not None:
        ImageDraw.Draw(base).ellipse(
            _box(cx, cy, raio),
            outline=contorno,
            width=_px(largura_contorno),
        )


def _pintar_camada_solida(
    base: Image.Image, mascara: Image.Image, cor: tuple[int, int, int, int]
) -> None:
    camada = Image.new("RGBA", base.size, cor)
    base.paste(camada, (0, 0), mascara)


def _curva_quadratica(
    p0: tuple[float, float],
    controle: tuple[float, float],
    p1: tuple[float, float],
    passos: int = 16,
) -> list[tuple[float, float]]:
    pontos: list[tuple[float, float]] = []
    for i in range(passos + 1):
        t = i / passos
        mt = 1.0 - t
        x = mt * mt * p0[0] + 2 * mt * t * controle[0] + t * t * p1[0]
        y = mt * mt * p0[1] + 2 * mt * t * controle[1] + t * t * p1[1]
        pontos.append((x, y))
    return pontos


def _curva_cubica(
    p0: tuple[float, float],
    c1: tuple[float, float],
    c2: tuple[float, float],
    p3: tuple[float, float],
    passos: int = 18,
) -> list[tuple[float, float]]:
    pontos: list[tuple[float, float]] = []
    for i in range(passos + 1):
        t = i / passos
        mt = 1.0 - t
        x = (
            mt**3 * p0[0]
            + 3 * mt * mt * t * c1[0]
            + 3 * mt * t * t * c2[0]
            + t**3 * p3[0]
        )
        y = (
            mt**3 * p0[1]
            + 3 * mt * mt * t * c1[1]
            + 3 * mt * t * t * c2[1]
            + t**3 * p3[1]
        )
        pontos.append((x, y))
    return pontos


def _poligono_pena(
    raiz: tuple[float, float], ponta: tuple[float, float], largura: float
) -> list[tuple[float, float]]:
    dx = ponta[0] - raiz[0]
    dy = ponta[1] - raiz[1]
    comprimento = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / comprimento, dx / comprimento
    mx = (raiz[0] + ponta[0]) / 2.0
    my = (raiz[1] + ponta[1]) / 2.0
    ctrl1 = (mx + nx * largura / 2.0, my + ny * largura / 2.0)
    ctrl2 = (mx - nx * largura / 2.0, my - ny * largura / 2.0)
    lado1 = _curva_quadratica(raiz, ctrl1, ponta, 16)
    lado2 = _curva_quadratica(raiz, ctrl2, ponta, 16)
    return lado1 + list(reversed(lado2[1:-1]))


def _estrela_pontas(
    cx: float, cy: float, raio_externo: float, raio_interno: float, pontas: int = 5
) -> list[tuple[float, float]]:
    pontos: list[tuple[float, float]] = []
    for i in range(pontas * 2):
        raio = raio_externo if i % 2 == 0 else raio_interno
        angulo = -math.pi / 2.0 + i * math.pi / pontas
        pontos.append((cx + raio * math.cos(angulo), cy + raio * math.sin(angulo)))
    return pontos


def _base_brasao(gradiente_campo: Image.Image) -> Image.Image:
    """Cria o medalhão circular dourado com borda dupla e campo esmaltado."""
    lado = _LADO_MEDALHA_INTERNO
    img = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
    cx, cy, raio = 128.0, 112.0, 100.0

    # Sombra suave atrás do brasão para dar profundidade no PDF.
    sombra = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
    ImageDraw.Draw(sombra).ellipse(
        _box(cx, cy + 4.0, raio), fill=(26, 6, 13, 120)
    )
    sombra = sombra.filter(ImageFilter.GaussianBlur(_px(4.2)))
    img.alpha_composite(sombra)

    # Aro externo metálico dourado.
    ouro = _grad_ouro()
    _pintar_circulo(img, cx, cy, raio, ouro)
    desenho = ImageDraw.Draw(img)
    desenho.ellipse(_box(cx, cy, raio), outline=(92, 62, 10, 255), width=_px(2.2))
    desenho.ellipse(
        _box(cx, cy, raio - 6.4), outline=(255, 244, 196, 180), width=_px(1.1)
    )
    desenho.arc(
        _box(cx, cy, raio - 4.5),
        start=188,
        end=252,
        fill=(255, 252, 230, 235),
        width=_px(1.8),
    )
    desenho.arc(
        _box(cx, cy, raio - 4.0),
        start=22,
        end=58,
        fill=(255, 240, 176, 150),
        width=_px(1.2),
    )

    # Campo interno + segundo filete dourado (borda dupla).
    raio_campo = 88.5
    campo = _mascara_circulo(cx, cy, raio_campo)
    img.paste(gradiente_campo, (0, 0), campo)
    desenho = ImageDraw.Draw(img)
    desenho.ellipse(
        _box(cx, cy, raio_campo), outline=(96, 66, 12, 255), width=_px(2.3)
    )
    desenho.ellipse(
        _box(cx, cy, 83.2), outline=(238, 202, 108, 235), width=_px(1.7)
    )
    desenho.arc(
        _box(cx, cy, 83.2),
        start=195,
        end=250,
        fill=(255, 248, 214, 220),
        width=_px(1.3),
    )
    return img


def _desenhar_fita(img: Image.Image) -> None:
    """Fita litúrgica bordô com acabamento dourado na parte inferior."""
    lado = _LADO_MEDALHA_INTERNO
    pontos = [
        (26.0, 186.0),
        (230.0, 186.0),
        (210.0, 205.0),
        (230.0, 224.0),
        (26.0, 224.0),
        (46.0, 205.0),
    ]
    sombra = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
    imagem_sombra = [(_px(x), _px(y + 3.0)) for x, y in pontos]
    ImageDraw.Draw(sombra).polygon(imagem_sombra, fill=(20, 4, 10, 120))
    sombra = sombra.filter(ImageFilter.GaussianBlur(_px(2.4)))
    img.alpha_composite(sombra)

    _pintar_poligono(
        img,
        pontos,
        _grad_fita(),
        contorno=(240, 205, 112, 255),
        largura_contorno=1.8,
    )
    desenho = ImageDraw.Draw(img)
    desenho.line(
        [(_px(38), _px(190.5)), (_px(218), _px(190.5))],
        fill=(243, 212, 128, 210),
        width=_px(1.0),
    )
    desenho.line(
        [(_px(38), _px(219.5)), (_px(218), _px(219.5))],
        fill=(243, 212, 128, 170),
        width=_px(1.0),
    )
    losango = [(128.0, 198.0), (135.5, 205.0), (128.0, 212.0), (120.5, 205.0)]
    _pintar_poligono(
        img, losango, _grad_ouro(), contorno=(94, 62, 10, 255), largura_contorno=1.4
    )
    desenho = ImageDraw.Draw(img)
    for x in (104.0, 152.0):
        desenho.ellipse(_box(x, 205.0, 2.0), fill=(244, 214, 132, 240))


def _desenhar_cruz(
    img: Image.Image,
    cx: float,
    topo: float,
    altura: float,
    braco_y: float,
    largura_braco: float,
    espessura: float,
    gradiente: Image.Image | None = None,
) -> None:
    """Cruz latina dourada com contorno e cantos arredondados."""
    gradiente = gradiente or _grad_ouro()
    contorno = (94, 62, 10, 255)
    borda = 1.8
    desenho = ImageDraw.Draw(img)
    raio = espessura * 0.32
    # Contorno (silhueta ligeiramente maior).
    desenho.rounded_rectangle(
        _box(cx, topo + altura / 2.0, espessura / 2.0 + borda, altura / 2.0 + borda),
        radius=_px(raio + borda),
        fill=contorno,
    )
    desenho.rounded_rectangle(
        _box(
            cx,
            braco_y,
            largura_braco / 2.0 + borda,
            espessura / 2.0 + borda,
        ),
        radius=_px(raio + borda),
        fill=contorno,
    )
    # Preenchimento metálico.
    mascara = Image.new("L", (_LADO_MEDALHA_INTERNO, _LADO_MEDALHA_INTERNO), 0)
    md = ImageDraw.Draw(mascara)
    md.rounded_rectangle(
        _box(cx, topo + altura / 2.0, espessura / 2.0, altura / 2.0),
        radius=_px(raio),
        fill=255,
    )
    md.rounded_rectangle(
        _box(cx, braco_y, largura_braco / 2.0, espessura / 2.0),
        radius=_px(raio),
        fill=255,
    )
    img.paste(gradiente, (0, 0), mascara)
    desenho = ImageDraw.Draw(img)
    desenho.line(
        [(_px(cx - espessura * 0.18), _px(topo + 3.5)),
         (_px(cx - espessura * 0.18), _px(topo + altura - 4.0))],
        fill=(255, 248, 210, 170),
        width=_px(1.0),
    )


def _mascara_texto(
    texto: str,
    nome_fonte: str,
    tamanho: float,
    cx: float,
    cy: float,
    contorno: float = 0.0,
) -> Image.Image:
    mascara = Image.new("L", (_LADO_MEDALHA_INTERNO, _LADO_MEDALHA_INTERNO), 0)
    desenho = ImageDraw.Draw(mascara)
    fonte = _fonte_medalha(nome_fonte, _px(tamanho))
    bbox = desenho.textbbox((0, 0), texto, font=fonte)
    largura = bbox[2] - bbox[0]
    altura = bbox[3] - bbox[1]
    x = _px(cx) - largura / 2.0 - bbox[0]
    y = _px(cy) - altura / 2.0 - bbox[1]
    desenho.text(
        (x, y),
        texto,
        font=fonte,
        fill=255,
        stroke_width=_px(contorno),
        stroke_fill=255,
    )
    return mascara


def _desenhar_numero(
    img: Image.Image, texto: str, cx: float, cy: float, tamanho: float
) -> None:
    fonte = "DejaVuSerif-Bold.ttf"
    sombra = _mascara_texto(texto, fonte, tamanho, cx, cy + 2.4, contorno=2.0)
    _pintar_camada_solida(img, sombra, (38, 8, 18, 150))
    contorno = _mascara_texto(texto, fonte, tamanho, cx, cy, contorno=2.0)
    _pintar_camada_solida(img, contorno, (92, 62, 10, 255))
    preenchimento = _mascara_texto(texto, fonte, tamanho, cx, cy)
    img.paste(_grad_ouro(), (0, 0), preenchimento)


def _desenhar_10_missas() -> Image.Image:
    img = _base_brasao(_grad_bordo())
    _desenhar_cruz(img, 128.0, 47.0, 37.0, 61.0, 25.0, 7.0)
    _desenhar_numero(img, "10", 128.0, 128.0, 84.0)
    _desenhar_fita(img)
    return img


def _poligonos_ramo_louros() -> tuple[list[tuple[float, float]], list[list[tuple[float, float]]]]:
    cx, cy = 128.0, 111.0
    rx, ry = 61.0, 65.0
    pontos: list[tuple[float, float]] = []
    total = 14
    for i in range(total + 1):
        ang = math.radians(100.0 + (242.0 - 100.0) * i / total)
        pontos.append((cx + rx * math.cos(ang), cy + ry * math.sin(ang)))
    folhas: list[list[tuple[float, float]]] = []
    for i in range(1, len(pontos) - 1):
        p = pontos[i]
        anterior = pontos[i - 1]
        proximo = pontos[i + 1]
        angulo = math.atan2(proximo[1] - anterior[1], proximo[0] - anterior[0])
        lado = 1.0 if i % 2 else -1.0
        angulo_folha = angulo + lado * math.radians(56.0)
        comprimento = 16.5 - abs(i - 7) * 0.25
        ponta = (
            p[0] + math.cos(angulo_folha) * comprimento,
            p[1] + math.sin(angulo_folha) * comprimento,
        )
        folhas.append(_poligono_pena(p, ponta, 8.0))
    # Folha terminal na ponta do ramo.
    p_fim = pontos[-1]
    anterior = pontos[-2]
    angulo = math.atan2(p_fim[1] - anterior[1], p_fim[0] - anterior[0])
    ponta = (
        p_fim[0] + math.cos(angulo) * 14.0,
        p_fim[1] + math.sin(angulo) * 14.0,
    )
    folhas.append(_poligono_pena(p_fim, ponta, 7.5))
    return pontos, folhas


def _desenhar_coroa_louros(img: Image.Image) -> None:
    pontos, folhas = _poligonos_ramo_louros()
    gradiente = _grad_ouro()
    contorno = (104, 72, 12, 255)
    desenho = ImageDraw.Draw(img)
    for espelhar in (False, True):
        pts_ramo = [(256.0 - x, y) if espelhar else (x, y) for x, y in pontos]
        desenho = ImageDraw.Draw(img)
        desenho.line(
            [(_px(x), _px(y)) for x, y in pts_ramo],
            fill=contorno,
            width=_px(2.4),
            joint="curve",
        )
        desenho.line(
            [(_px(x), _px(y)) for x, y in pts_ramo],
            fill=(244, 214, 130, 255),
            width=_px(1.0),
            joint="curve",
        )
        for folha in folhas:
            pts_folha = [
                (256.0 - x, y) if espelhar else (x, y) for x, y in folha
            ]
            _pintar_poligono(img, pts_folha, gradiente, contorno, 1.5)


def _desenhar_25_missas() -> Image.Image:
    img = _base_brasao(_grad_bordo())
    _desenhar_coroa_louros(img)
    _desenhar_numero(img, "25", 128.0, 118.0, 76.0)
    _desenhar_fita(img)
    return img


def _desenhar_asas_anjo(img: Image.Image) -> None:
    gradiente = _grad_pagina()
    contorno = (112, 80, 12, 255)
    penas = (
        ((127.0, 132.0), (58.0, 154.0), 16.0),
        ((127.0, 121.0), (42.0, 120.0), 18.5),
        ((127.0, 110.0), (50.0, 88.0), 17.0),
    )
    for espelhar in (False, True):
        for raiz, ponta, largura in penas:
            r = (256.0 - raiz[0], raiz[1]) if espelhar else raiz
            p = (256.0 - ponta[0], ponta[1]) if espelhar else ponta
            pts = _poligono_pena(r, p, largura)
            _pintar_poligono(img, pts, gradiente, contorno, 2.0)
            # Nervura central discreta da pena.
            desenho = ImageDraw.Draw(img)
            inicio = (r[0] * 0.22 + p[0] * 0.78, r[1] * 0.22 + p[1] * 0.78)
            fim = (r[0] * 0.08 + p[0] * 0.92, r[1] * 0.08 + p[1] * 0.92)
            desenho.line(
                [(_px(inicio[0]), _px(inicio[1])), (_px(fim[0]), _px(fim[1]))],
                fill=(222, 190, 108, 220),
                width=_px(1.15),
            )


def _desenhar_halo_anjo(img: Image.Image) -> None:
    lado = _LADO_MEDALHA_INTERNO
    cx, cy = 128.0, 69.0
    brilho = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
    ImageDraw.Draw(brilho).ellipse(
        _box(cx, cy, 33.0, 15.5), fill=(255, 241, 172, 145)
    )
    brilho = brilho.filter(ImageFilter.GaussianBlur(_px(5.0)))
    img.alpha_composite(brilho)

    mascara = Image.new("L", (lado, lado), 0)
    desenho = ImageDraw.Draw(mascara)
    desenho.ellipse(_box(cx, cy, 28.5, 11.5), fill=255)
    desenho.ellipse(_box(cx, cy, 19.5, 5.5), fill=0)
    img.paste(_grad_ouro(), (0, 0), mascara)
    desenho = ImageDraw.Draw(img)
    desenho.ellipse(
        _box(cx, cy, 28.5, 11.5), outline=(94, 62, 10, 255), width=_px(1.7)
    )
    desenho.ellipse(
        _box(cx, cy, 19.5, 5.5), outline=(94, 62, 10, 255), width=_px(1.5)
    )
    desenho.arc(
        _box(cx, cy, 24.0, 8.5),
        start=200,
        end=295,
        fill=(255, 252, 230, 225),
        width=_px(1.2),
    )


def _desenhar_anjo_guarda() -> Image.Image:
    img = _base_brasao(_grad_azul())
    _desenhar_asas_anjo(img)
    _desenhar_halo_anjo(img)
    _desenhar_fita(img)
    return img


def _pontos_escudo(
    cx: float, topo: float, largura: float, altura: float
) -> list[tuple[float, float]]:
    esq = cx - largura / 2.0
    dir_ = cx + largura / 2.0
    ombro = topo + altura * 0.50
    fundo = topo + altura
    pontos: list[tuple[float, float]] = [(esq, topo), (dir_, topo), (dir_, ombro)]
    pontos += _curva_cubica(
        (dir_, ombro),
        (dir_, topo + altura * 0.78),
        (cx + largura * 0.24, topo + altura * 0.94),
        (cx, fundo),
    )[1:]
    pontos += _curva_cubica(
        (cx, fundo),
        (cx - largura * 0.24, topo + altura * 0.94),
        (esq, topo + altura * 0.78),
        (esq, ombro),
    )[1:]
    return pontos


def _desenhar_escudo(img: Image.Image) -> None:
    externo = _pontos_escudo(128.0, 76.0, 88.0, 88.0)
    _pintar_poligono(
        img, externo, _grad_ouro(), contorno=(94, 62, 10, 255), largura_contorno=2.0
    )
    interno = _pontos_escudo(128.0, 82.0, 75.0, 76.0)
    _pintar_poligono(
        img,
        interno,
        _grad_bordo(),
        contorno=(244, 214, 132, 255),
        largura_contorno=1.5,
    )


def _desenhar_estrela_brilhante(img: Image.Image) -> None:
    lado = _LADO_MEDALHA_INTERNO
    cx, cy = 128.0, 117.0
    brilho = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
    ImageDraw.Draw(brilho).ellipse(
        _box(cx, cy, 29.0), fill=(255, 246, 190, 150)
    )
    brilho = brilho.filter(ImageFilter.GaussianBlur(_px(6.5)))
    img.alpha_composite(brilho)

    estrela = _estrela_pontas(cx, cy, 30.0, 12.8)
    _pintar_poligono(
        img, estrela, _grad_estrela(), contorno=(94, 62, 10, 255), largura_contorno=1.8
    )
    # Pequenos raios de brilho ao redor da estrela.
    desenho = ImageDraw.Draw(img)
    for angulo_graus, comprimento in (
        (35.0, 6.5),
        (145.0, 6.5),
        (215.0, 5.5),
        (325.0, 5.5),
    ):
        ang = math.radians(angulo_graus)
        x1 = cx + math.cos(ang) * 34.0
        y1 = cy + math.sin(ang) * 34.0
        x2 = cx + math.cos(ang) * (34.0 + comprimento)
        y2 = cy + math.sin(ang) * (34.0 + comprimento)
        desenho.line(
            [(_px(x1), _px(y1)), (_px(x2), _px(y2))],
            fill=(255, 246, 190, 230),
            width=_px(1.4),
        )


def _desenhar_assiduo() -> Image.Image:
    img = _base_brasao(_grad_ouro_radial())
    _desenhar_escudo(img)
    _desenhar_estrela_brilhante(img)
    _desenhar_fita(img)
    return img


def _desenhar_livro_missal(img: Image.Image) -> None:
    grad_capa = _gradiente_medalha(
        _LADO_MEDALHA_INTERNO,
        (
            (0.00, (112, 24, 48, 255)),
            (0.55, (78, 14, 34, 255)),
            (1.00, (46, 7, 20, 255)),
        ),
        "linear",
        60.0,
    )
    # Capa do Missal (contorno mais largo, com laterais arredondadas).
    capa: list[tuple[float, float]] = [(128.0, 107.0)]
    capa += _curva_cubica(
        (128.0, 107.0), (108.0, 96.0), (88.0, 92.0), (67.0, 95.0)
    )[1:]
    capa += _curva_cubica(
        (67.0, 95.0), (64.0, 113.0), (62.0, 134.0), (61.0, 152.0)
    )[1:]
    capa += _curva_cubica(
        (61.0, 152.0), (82.0, 161.0), (108.0, 167.0), (128.0, 172.0)
    )[1:]
    capa += _curva_cubica(
        (128.0, 172.0), (148.0, 167.0), (174.0, 161.0), (195.0, 152.0)
    )[1:]
    capa += _curva_cubica(
        (195.0, 152.0), (194.0, 134.0), (192.0, 113.0), (189.0, 95.0)
    )[1:]
    capa += _curva_cubica(
        (189.0, 95.0), (168.0, 92.0), (148.0, 96.0), (128.0, 107.0)
    )[1:]
    _pintar_poligono(
        img, capa, grad_capa, contorno=(240, 205, 112, 255), largura_contorno=1.8
    )

    # Página esquerda (a direita é espelhada).
    pagina_esq: list[tuple[float, float]] = []
    pagina_esq += _curva_cubica(
        (128.0, 111.0), (112.0, 101.0), (92.0, 97.0), (73.0, 100.0)
    )
    pagina_esq += _curva_cubica(
        (73.0, 100.0), (70.0, 117.0), (68.0, 137.0), (67.0, 153.0)
    )[1:]
    pagina_esq += _curva_cubica(
        (67.0, 153.0), (87.0, 159.0), (110.0, 164.0), (128.0, 166.0)
    )[1:]
    pagina_esq.append((128.0, 111.0))

    grad_pagina = _grad_pagina()
    contorno_pagina = (124, 92, 30, 255)
    for espelhar in (False, True):
        pagina = [
            (256.0 - x, y) if espelhar else (x, y) for x, y in pagina_esq
        ]
        _pintar_poligono(img, pagina, grad_pagina, contorno_pagina, 1.8)
        desenho = ImageDraw.Draw(img)
        for y_linha, x_ini, x_fim in (
            (121.0, 84.0, 116.0),
            (130.0, 82.0, 116.0),
            (139.0, 80.0, 116.0),
            (148.0, 78.0, 116.0),
        ):
            x1, x2 = x_ini, x_fim
            if espelhar:
                x1, x2 = 256.0 - x_fim, 256.0 - x_ini
            desenho.line(
                [(_px(x1), _px(y_linha)), (_px(x2), _px(y_linha))],
                fill=(174, 142, 86, 185),
                width=_px(1.15),
            )
    desenho = ImageDraw.Draw(img)
    desenho.line(
        [(_px(128.0), _px(111.0)), (_px(128.0), _px(166.0))],
        fill=(104, 74, 20, 255),
        width=_px(2.2),
    )


def _desenhar_aplicado() -> Image.Image:
    img = _base_brasao(_grad_bordo())
    _desenhar_cruz(img, 128.0, 47.0, 62.0, 65.0, 26.0, 8.0)
    _desenhar_livro_missal(img)
    _desenhar_fita(img)
    return img


@lru_cache(maxsize=8)
def _icone_medalha_interno(tipo: str) -> Image.Image:
    if tipo == "10_missas":
        img = _desenhar_10_missas()
    elif tipo == "25_missas":
        img = _desenhar_25_missas()
    elif tipo == "anjo_guarda":
        img = _desenhar_anjo_guarda()
    elif tipo == "assiduo":
        img = _desenhar_assiduo()
    elif tipo == "aplicado":
        img = _desenhar_aplicado()
    else:
        raise ValueError(f"Tipo de medalha desconhecido: {tipo!r}")
    return img.resize((_LADO_MEDALHA, _LADO_MEDALHA), Image.Resampling.LANCZOS)


def _normalizar_tipo_medalha(tipo: Any) -> str:
    """Aceita a chave canônica, o id do banco ou o nome exibido da medalha."""
    bruto = str(tipo or "").strip()
    if not bruto:
        raise ValueError("Tipo de medalha não informado.")
    if bruto in TIPOS_ICONES_MEDALHAS:
        return bruto
    direto = ICONES_MEDALHAS.get(bruto)
    if direto:
        return direto
    base = unicodedata.normalize("NFKD", bruto)
    base = "".join(ch for ch in base if not unicodedata.combining(ch))
    chave = re.sub(r"[^a-z0-9]+", "_", base.casefold()).strip("_")
    aliases = {
        "10_missas": "10_missas",
        "10_missas_servidas": "10_missas",
        "dez_missas": "10_missas",
        "10": "10_missas",
        "25_missas": "25_missas",
        "25_missas_servidas": "25_missas",
        "vinte_cinco_missas": "25_missas",
        "25": "25_missas",
        "anjo_guarda": "anjo_guarda",
        "anjo_da_guarda": "anjo_guarda",
        "assiduo": "assiduo",
        "cem_por_cento": "assiduo",
        "100_assiduo": "assiduo",
        "aplicado": "aplicado",
        "coroinha_aplicado": "aplicado",
        "livro": "aplicado",
    }
    if chave in aliases:
        return aliases[chave]
    if "25" in chave and "missa" in chave:
        return "25_missas"
    if "10" in chave and "missa" in chave:
        return "10_missas"
    if "anjo" in chave:
        return "anjo_guarda"
    if "assidu" in chave:
        return "assiduo"
    if "aplic" in chave:
        return "aplicado"
    raise ValueError(f"Tipo de medalha desconhecido: {tipo!r}")


def gerar_icone_medalha(tipo: str) -> Image.Image:
    """Gera um brasão vetorial 256x256 (RGBA, fundo transparente) da medalha.

    ``tipo`` aceita as chaves ``10_missas``, ``25_missas``, ``anjo_guarda``,
    ``assiduo`` e ``aplicado``, além do nome exibido ou do id da medalha.
    """
    chave = _normalizar_tipo_medalha(tipo)
    return _icone_medalha_interno(chave).copy()


@lru_cache(maxsize=8)
def _icone_medalha_png(tipo: str) -> bytes:
    chave = _normalizar_tipo_medalha(tipo)
    imagem = _icone_medalha_interno(chave)
    buffer = io.BytesIO()
    imagem.save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()


def _parse_data(valor: Any) -> date:
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    if valor:
        texto = str(valor).strip()[:10]
        for formato in ("%Y-%m-%d", "%d/%m/%Y"):
            try:
                return datetime.strptime(texto, formato).date()
            except ValueError:
                continue
    return date.today()


def _tempo_pastoral(data_ingresso: Any, hoje: date | None = None) -> str | None:
    """Tempo de pastoral em anos/meses (ex.: ``5 anos e 2 meses``)."""
    if not data_ingresso:
        return None
    if isinstance(data_ingresso, datetime):
        inicio = data_ingresso.date()
    elif isinstance(data_ingresso, date):
        inicio = data_ingresso
    else:
        inicio = None
        texto = str(data_ingresso).strip()
        for formato, recorte in (("%Y-%m-%d", 10), ("%d/%m/%Y", 10)):
            try:
                inicio = datetime.strptime(texto[:recorte], formato).date()
                break
            except ValueError:
                continue
        if inicio is None:
            return None
    referencia = hoje or date.today()
    if inicio > referencia:
        return None
    anos = referencia.year - inicio.year
    meses = referencia.month - inicio.month
    if referencia.day < inicio.day:
        meses -= 1
    if meses < 0:
        anos -= 1
        meses += 12
    if anos == 0 and meses == 0:
        return "menos de 1 mês"
    partes: list[str] = []
    if anos:
        partes.append(f"{anos} ano" + ("" if anos == 1 else "s"))
    if meses:
        partes.append(f"{meses} " + ("mês" if meses == 1 else "meses"))
    return " e ".join(partes)


def _quebrar_linhas(
    texto: str, fonte: str, tamanho: float, largura_max: float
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


def _calcular_texto_ajustado(
    texto: str,
    fonte: str,
    largura_max: float,
    tamanho_max: float,
    tamanho_min: float,
    max_linhas: int = 2,
) -> tuple[list[str], float]:
    """Calcula linhas e tamanho da fonte sem desenhar (para medir o bloco)."""
    linhas = [str(texto or "")]
    tamanho = tamanho_min
    for tam in range(int(tamanho_max), int(tamanho_min) - 1, -1):
        linhas = _quebrar_linhas(texto, fonte, tam, largura_max)
        if len(linhas) <= max_linhas:
            tamanho = tam
            break
    if len(linhas) > max_linhas:
        linhas = linhas[:max_linhas]
    return linhas, float(tamanho)


def _desenhar_texto_ajustado(
    c: pdfcanvas.Canvas,
    texto: str,
    cx: float,
    y_primeira_linha: float,
    largura_max: float,
    fonte: str,
    cor: Any,
    tamanho_max: float,
    tamanho_min: float,
    max_linhas: int = 2,
    fator_linha: float = 1.16,
) -> tuple[float, list[str], float]:
    """Desenha texto centralizado reduzindo a fonte para caber em ``max_linhas``."""
    linhas, tamanho = _calcular_texto_ajustado(
        texto, fonte, largura_max, tamanho_max, tamanho_min, max_linhas
    )
    c.setFont(fonte, tamanho)
    c.setFillColor(cor)
    altura_linha = tamanho * fator_linha
    for indice, linha in enumerate(linhas):
        c.drawCentredString(cx, y_primeira_linha - indice * altura_linha, linha)
    y_ultima = y_primeira_linha - (len(linhas) - 1) * altura_linha
    return y_ultima, linhas, tamanho


def _desenhar_texto_espacado(
    c: pdfcanvas.Canvas,
    texto: str,
    cx: float,
    y: float,
    fonte: str,
    tamanho: float,
    cor: Any,
    espaco: float,
) -> None:
    """Desenha texto centralizado com espaçamento entre letras (tracking)."""
    larguras = [pdfmetrics.stringWidth(ch, fonte, tamanho) for ch in texto]
    largura_total = sum(larguras) + espaco * max(0, len(texto) - 1)
    x = cx - largura_total / 2.0
    c.setFont(fonte, tamanho)
    c.setFillColor(cor)
    for ch, largura_ch in zip(texto, larguras):
        c.drawString(x, y, ch)
        x += largura_ch + espaco


def _losango(
    c: pdfcanvas.Canvas, cx: float, cy: float, raio: float, cor: Any
) -> None:
    caminho = c.beginPath()
    caminho.moveTo(cx, cy + raio)
    caminho.lineTo(cx + raio, cy)
    caminho.lineTo(cx, cy - raio)
    caminho.lineTo(cx - raio, cy)
    caminho.close()
    c.setFillColor(cor)
    c.drawPath(caminho, fill=1, stroke=0)


def _desenhar_borda(
    c: pdfcanvas.Canvas, largura: float, altura: float, paleta: dict[str, Any]
) -> None:
    c.saveState()
    c.setFillColor(paleta["fundo"])
    c.rect(0, 0, largura, altura, fill=1, stroke=0)

    # Moldura tripla (dourada externa, cor primária interna e filete dourado)
    c.setStrokeColor(paleta["ouro"])
    c.setLineWidth(3.0)
    c.rect(18, 18, largura - 36, altura - 36, fill=0, stroke=1)
    c.setStrokeColor(paleta["primaria"])
    c.setLineWidth(0.9)
    c.rect(27, 27, largura - 54, altura - 54, fill=0, stroke=1)
    c.setStrokeColor(paleta["ouro"])
    c.setLineWidth(0.45)
    c.rect(32, 32, largura - 64, altura - 64, fill=0, stroke=1)

    # Cantoneiras litúrgicas com losangos
    for x in (27, largura - 27):
        for y in (27, altura - 27):
            _losango(c, x, y, 5.0, paleta["ouro"])
            _losango(c, x, y, 2.1, paleta["primaria"])
    for x in (45, largura - 45):
        for y in (45, altura - 45):
            _losango(c, x, y, 2.0, paleta["ouro"])

    # Faixas decorativas no topo e na base (a do topo fica acima do título
    # "PASTORAL DOS COROINHAS", sem cruzar o texto).
    c.setStrokeColor(paleta["ouro"])
    c.setLineWidth(0.6)
    c.line(58, altura - 36, largura - 58, altura - 36)
    c.line(58, 40, largura - 58, 40)
    c.restoreState()


def _desenhar_foto(
    c: pdfcanvas.Canvas,
    foto: Any,
    nome: str,
    cx: float,
    cy: float,
    raio: float = 60.0,
    paleta: dict[str, Any] | None = None,
) -> None:
    """Desenha a foto/avatar circular com aro branco e dourado."""
    paleta = paleta or _PALETAS[MODELO_PADRAO]
    try:
        imagem = bc._carregar_foto(foto, nome)
        lado_px = 560
        recorte = bc._foto_circular(imagem, lado_px)
        fundo = Image.new("RGB", (lado_px, lado_px), paleta["fundo_rgb"])
        fundo.paste(recorte, (0, 0), recorte)
        buffer = io.BytesIO()
        fundo.save(buffer, format="PNG")
        buffer.seek(0)
        c.saveState()
        c.drawImage(
            ImageReader(buffer),
            cx - raio,
            cy - raio,
            width=raio * 2,
            height=raio * 2,
        )
        # Borda dupla dourada de 4 pt (dois aros concêntricos).
        c.setStrokeColor(paleta["ouro"])
        c.setLineWidth(4.0)
        c.circle(cx, cy, raio + 10.0, stroke=1, fill=0)
        c.setStrokeColor(paleta["ouro_escuro"])
        c.setLineWidth(4.0)
        c.circle(cx, cy, raio + 3.0, stroke=1, fill=0)
        c.restoreState()
    except Exception:
        # Em último caso, desenha um medalhão vazio para não quebrar o PDF.
        c.saveState()
        c.setFillColor(paleta["ouro_claro"])
        c.setStrokeColor(paleta["ouro"])
        c.setLineWidth(4.0)
        c.circle(cx, cy, raio, stroke=1, fill=1)
        c.restoreState()


def _normalizar_nomes_medalhas(medalhas: Any) -> list[str]:
    if medalhas is None:
        return []
    if isinstance(medalhas, (str, dict)):
        medalhas = [medalhas]
    return conquistas.nomes_medalhas(list(medalhas))


def _tipo_icone_medalha(nome: str) -> str | None:
    try:
        return _normalizar_tipo_medalha(nome)
    except ValueError:
        return None


def _desenhar_medalhas(
    c: pdfcanvas.Canvas,
    medalhas: Any,
    cx: float,
    y_topo: float,
    largura_max: float,
    paleta: dict[str, Any] | None = None,
    escala: float = 1.0,
) -> float:
    """Desenha os brasões das medalhas com o título centralizado abaixo.

    Cada insígnia é gerada na hora com Pillow (256x256, fundo transparente) e
    alinhada em fileira(s) centralizada(s); devolve o y final (base do texto).
    ``escala`` reduz proporcionalmente ícones, textos e espaçamentos quando o
    bloco precisa caber na área livre do certificado.
    """
    paleta = paleta or _PALETAS[MODELO_PADRAO]
    nomes = _normalizar_nomes_medalhas(medalhas)
    fonte_reg = _fontes()["regular"]
    fonte_neg = _fontes()["negrito"]

    _desenhar_texto_espacado(
        c,
        "MEDALHAS CONQUISTADAS",
        cx,
        y_topo,
        fonte_neg,
        10.0 * escala,
        paleta["ouro_escuro"],
        1.2 * escala,
    )

    if not nomes:
        y = y_topo - 17.0 * escala
        c.setFont(fonte_reg, 10.2 * escala)
        c.setFillColor(paleta["cinza"])
        c.drawCentredString(
            cx, y, "Ainda em caminho — continue servindo com fidelidade!"
        )
        return y

    lado = 36.0 * escala
    tamanho_rotulo = 7.4 * escala
    espaco_rotulo = 2.6 * escala
    gap = 12.0 * escala
    ascent, descent = pdfmetrics.getAscentDescent(fonte_reg, tamanho_rotulo)
    tipos = {nome: _tipo_icone_medalha(nome) for nome in nomes}
    larguras = {
        nome: max(
            lado,
            pdfmetrics.stringWidth(nome, fonte_reg, tamanho_rotulo) + 4.0 * escala,
        )
        for nome in nomes
    }

    linhas: list[list[str]] = []
    atual: list[str] = []
    largura_atual = 0.0
    for nome in nomes:
        largura_bloco = larguras[nome]
        extra = gap if atual else 0.0
        if atual and largura_atual + extra + largura_bloco > largura_max:
            linhas.append(atual)
            atual = [nome]
            largura_atual = largura_bloco
        else:
            atual.append(nome)
            largura_atual += extra + largura_bloco
    if atual:
        linhas.append(atual)

    y_topo_linha = y_topo - 13.0 * escala
    y_final = y_topo_linha
    for nomes_linha in linhas:
        total = (
            sum(larguras[nome] for nome in nomes_linha)
            + gap * (len(nomes_linha) - 1)
        )
        x = cx - total / 2.0
        y_base_icone = y_topo_linha - lado
        y_topo_rotulo = y_base_icone - espaco_rotulo
        y_base_rotulo = y_topo_rotulo - ascent
        for nome in nomes_linha:
            largura_bloco = larguras[nome]
            x_centro = x + largura_bloco / 2.0
            tipo = tipos.get(nome)
            if tipo is not None:
                png = _icone_medalha_png(tipo)
                c.drawImage(
                    ImageReader(io.BytesIO(png)),
                    x_centro - lado / 2.0,
                    y_base_icone,
                    width=lado,
                    height=lado,
                    mask="auto",
                )
            else:
                c.setFont(fonte_neg, lado * 0.55)
                c.setFillColor(paleta["ouro"])
                c.drawCentredString(
                    x_centro,
                    y_base_icone + lado * 0.22,
                    "★",
                )
            c.setFont(fonte_reg, tamanho_rotulo)
            c.setFillColor(paleta["primaria"])
            c.drawCentredString(x_centro, y_base_rotulo, nome)
            x += largura_bloco + gap
        y_final = y_base_rotulo + descent
        y_topo_linha = y_final - 6.0 * escala
    return y_final


def nome_arquivo_certificado(nome: Any) -> str:
    """Nome de arquivo seguro para o PDF, ex.: ``certificado_ana_clara.pdf``."""
    base = unicodedata.normalize("NFKD", str(nome or "coroinha"))
    base = base.encode("ascii", "ignore").decode("ascii")
    base = re.sub(r"[^a-zA-Z0-9]+", "_", base).strip("_").lower()
    return f"certificado_{base[:48] or 'coroinha'}.pdf"


def _abrir_logo(logo: Any) -> Image.Image | None:
    """Abre a logo/brasão (bytes, caminho ou PIL) e devolve uma imagem PIL.

    Retorna ``None`` quando nada foi informado ou quando o arquivo não pode
    ser lido, para que o certificado continue sendo gerado sem a logo.
    """
    if not logo:
        return None
    try:
        if isinstance(logo, Image.Image):
            imagem = logo.copy()
        elif isinstance(logo, (bytes, bytearray, memoryview)):
            with Image.open(io.BytesIO(bytes(logo))) as aberta:
                imagem = aberta.copy()
        else:
            caminho = Path(str(logo))
            if not caminho.is_file():
                return None
            with Image.open(caminho) as aberta:
                imagem = aberta.copy()
        imagem = ImageOps.exif_transpose(imagem)
        imagem.load()
        if imagem.mode == "P" and "transparency" in imagem.info:
            imagem = imagem.convert("RGBA")
        elif imagem.mode not in ("RGB", "RGBA"):
            imagem = imagem.convert("RGB")
        if max(imagem.size) > 1200:
            imagem.thumbnail((1200, 1200), Image.Resampling.LANCZOS)
        return imagem
    except Exception:
        return None


def _limitar_float(valor: Any, minimo: float, maximo: float, padrao: float) -> float:
    """Converte para float e limita ao intervalo ``[minimo, maximo]``."""
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        return padrao
    if numero != numero:  # NaN
        return padrao
    return max(minimo, min(maximo, numero))


def _normalizar_posicao_logo(posicao: Any) -> str:
    """Aceita o rótulo completo ou aliases curtos da posição da logo."""
    texto = str(posicao or "").strip()
    if texto in POSICOES_LOGO_CERTIFICADO:
        return texto
    chave = unicodedata.normalize("NFKD", texto)
    chave = "".join(c for c in chave if not unicodedata.combining(c))
    chave = " ".join(chave.casefold().replace("_", " ").split())
    for alias, rotulo in _ALIASES_POSICAO_LOGO.items():
        alias_norm = unicodedata.normalize("NFKD", alias)
        alias_norm = "".join(c for c in alias_norm if not unicodedata.combining(c))
        alias_norm = " ".join(alias_norm.casefold().replace("_", " ").split())
        if chave == alias_norm:
            return rotulo
    return POSICAO_LOGO_PADRAO


def _medidas_logo(
    imagem: Image.Image | None, tamanho_logo: float
) -> tuple[float, float]:
    """Largura e altura (pt) da logo mantendo a proporção original."""
    if imagem is None:
        return 0.0, 0.0
    try:
        largura_px, altura_px = imagem.size
        if largura_px <= 0 or altura_px <= 0:
            return 0.0, 0.0
        largura = _limitar_float(
            tamanho_logo, LOGO_TAMANHO_MIN, LOGO_TAMANHO_MAX, LOGO_TAMANHO_PADRAO
        )
        altura = largura * (altura_px / largura_px)
        return largura, altura
    except Exception:
        return 0.0, 0.0


def _desenhar_logo(
    c: pdfcanvas.Canvas,
    imagem: Image.Image | None,
    x: float,
    y_base: float,
    largura: float,
    altura: float,
) -> None:
    """Desenha a logo no retângulo informado (canto inferior esquerdo em pt)."""
    if imagem is None or largura <= 0 or altura <= 0:
        return
    try:
        buffer = io.BytesIO()
        imagem.save(buffer, format="PNG")
        buffer.seek(0)
        c.saveState()
        c.drawImage(
            ImageReader(buffer),
            x,
            y_base,
            width=largura,
            height=altura,
            mask="auto",
        )
        c.restoreState()
    except Exception:
        return


def _medir_bloco_medalhas(
    medalhas: Any, largura_max: float, escala: float = 1.0
) -> float:
    """Altura aproximada (pt) do bloco 'MEDALHAS CONQUISTADAS' + insígnias."""
    fonte_reg = _fontes()["regular"]
    nomes = _normalizar_nomes_medalhas(medalhas)
    ascent_titulo = 10.0 * escala * 0.76
    if not nomes:
        return ascent_titulo + 17.0 * escala + 10.2 * escala * 0.24
    lado = 36.0 * escala
    tamanho_rotulo = 7.4 * escala
    espaco_rotulo = 2.6 * escala
    gap = 12.0 * escala
    ascent, descent = pdfmetrics.getAscentDescent(fonte_reg, tamanho_rotulo)
    larguras = {
        nome: max(
            lado,
            pdfmetrics.stringWidth(nome, fonte_reg, tamanho_rotulo) + 4.0 * escala,
        )
        for nome in nomes
    }
    linhas = 1
    largura_atual = 0.0
    for nome in nomes:
        largura_bloco = larguras[nome]
        extra = gap if largura_atual else 0.0
        if largura_atual and largura_atual + extra + largura_bloco > largura_max:
            linhas += 1
            largura_atual = largura_bloco
        else:
            largura_atual += extra + largura_bloco
    # O descent devolvido pelo ReportLab é negativo; a altura visual até a
    # base das letras é ascent + |descent|.
    altura_linha = lado + espaco_rotulo + ascent - descent
    return (
        ascent_titulo
        + 13.0 * escala
        + linhas * altura_linha
        + (linhas - 1) * 6.0 * escala
    )


def _eh_cargo_coordenacao(cargo: Any) -> bool:
    """Retorna True se o cargo informado for de coordenação."""
    base = unicodedata.normalize("NFKD", str(cargo or ""))
    texto = "".join(c for c in base if not unicodedata.combining(c)).casefold()
    return "coordenador" in texto


def _eh_cargo_cerimoniario(cargo: Any) -> bool:
    """Retorna True se o cargo informado for de Cerimoniário(a)."""
    base = unicodedata.normalize("NFKD", str(cargo or ""))
    texto = "".join(c for c in base if not unicodedata.combining(c)).casefold()
    return "cerimoniari" in texto


def gerar_certificado_pdf(
    nome: str,
    total_servidas: Any,
    medalhas: Any = None,
    foto: Any = None,
    capela: str = CAPELA_PADRAO,
    data_emissao: Any = None,
    data_ingresso: Any = None,
    modelo: str = MODELO_PADRAO,
    nome_paroco: str | None = None,
    nome_coordenador: str | None = None,
    logo: Any = None,
    cargo: str | None = None,
    logo_posicao: str = POSICAO_LOGO_PADRAO,
    tamanho_logo: float = LOGO_TAMANHO_PADRAO,
    ajuste_vertical_logo: float = LOGO_AJUSTE_PADRAO,
) -> bytes:
    """Gera o certificado em PDF (A4 paisagem) e devolve os bytes.

    ``foto`` aceita bytes, caminho de arquivo, imagem PIL ou ``None`` (avatar
    com as iniciais). ``medalhas`` pode ser a lista de dicts devolvida pelo
    ranking ou uma lista de nomes. ``data_ingresso`` (opcional) acrescenta o
    tempo de dedicação à capela no texto do certificado. ``modelo`` escolhe a
    paleta visual (veja ``MODELOS_CERTIFICADO``). ``nome_paroco`` e
    ``nome_coordenador`` (opcionais) são impressos abaixo das linhas de
    assinatura: à esquerda fica o Pároco, no centro o **Coordenador Geral da
    Pastoral** e à direita o(a) Coordenador(a) da Pastoral (ou o nome digitado).
    ``logo`` (opcional) é desenhada conforme ``logo_posicao`` (topo
    centralizado, cantos superiores ou rodapé centralizado acima da data),
    com largura ``tamanho_logo`` em pt (proporcional à imagem) e deslocamento
    vertical ``ajuste_vertical_logo``. No topo centralizado, o título
    "PASTORAL DOS COROINHAS" desce dinamicamente conforme a altura da logo
    para nunca encavalar nas letras.
    ``cargo`` (opcional) adapta o texto quando o(a) homenageado(a) for
    Cerimoniário ("serviu com dedicação como Cerimoniário...") ou de
    coordenação (Coordenador(a) / Coordenador(a) Geral).
    """
    fontes = _fontes()
    f_regular = fontes["regular"]
    f_negrito = fontes["negrito"]
    f_titulo = fontes["titulo"]
    paleta = _obter_paleta(modelo)

    largura, altura = TAMANHO_PAGINA
    centro_x = largura / 2.0

    try:
        total = max(0, int(total_servidas or 0))
    except (TypeError, ValueError):
        total = 0
    nome_limpo = str(nome or "Coroinha").strip() or "Coroinha"
    capela_limpa = str(capela or CAPELA_PADRAO).strip() or CAPELA_PADRAO
    paroco_limpo = str(nome_paroco or "").strip()
    coordenador_limpo = str(nome_coordenador or "").strip()
    emissao = _parse_data(data_emissao)
    tempo_pastoral = _tempo_pastoral(data_ingresso)
    coordenacao = _eh_cargo_coordenacao(cargo)
    cerimoniario = _eh_cargo_cerimoniario(cargo) and not coordenacao
    logo_imagem = _abrir_logo(logo)
    tem_logo = logo_imagem is not None
    posicao_logo = _normalizar_posicao_logo(logo_posicao)
    logo_largura, logo_altura = _medidas_logo(logo_imagem, tamanho_logo)
    ajuste_logo = _limitar_float(
        ajuste_vertical_logo, LOGO_AJUSTE_MIN, LOGO_AJUSTE_MAX, LOGO_AJUSTE_PADRAO
    )

    y_logo_topo = 556.0 + ajuste_logo
    if tem_logo and posicao_logo == LOGO_TOPO_CENTRALIZADO:
        # Desce o título conforme a altura da logo para nunca encavalar:
        # 12 pt entre a base da logo e a linha de base do título (fonte 10,2).
        y_pastoral = min(544.0, y_logo_topo - logo_altura - 12.0)
    else:
        y_pastoral = 544.0
    y_capela = y_pastoral - 26.0
    y_divisor = y_pastoral - 39.0
    y_certificado = y_pastoral - 72.0
    y_subtitulo = y_pastoral - 90.0

    buffer = io.BytesIO()
    c = pdfcanvas.Canvas(buffer, pagesize=TAMANHO_PAGINA)
    c.setTitle(f"Certificado - {nome_limpo}")
    c.setAuthor("Pastoral dos Coroinhas")
    c.setSubject("Certificado de Participação e Dedicação")

    _desenhar_borda(c, largura, altura, paleta)
    if tem_logo:
        if posicao_logo == LOGO_TOPO_CENTRALIZADO:
            x_logo = centro_x - logo_largura / 2.0
            y_logo_base = y_logo_topo - logo_altura
        elif posicao_logo == LOGO_CANTO_ESQUERDO:
            x_logo = 62.0
            y_logo_base = (552.0 + ajuste_logo) - logo_altura
        elif posicao_logo == LOGO_CANTO_DIREITO:
            x_logo = largura - 62.0 - logo_largura
            y_logo_base = (552.0 + ajuste_logo) - logo_altura
        else:  # rodapé centralizado, acima da data
            x_logo = centro_x - logo_largura / 2.0
            y_logo_base = 146.0 + ajuste_logo
        _desenhar_logo(
            c, logo_imagem, x_logo, y_logo_base, logo_largura, logo_altura
        )

    # ------------------------------------------------------------------ topo
    _desenhar_texto_espacado(
        c,
        "PASTORAL DOS COROINHAS",
        centro_x,
        y_pastoral,
        f_negrito,
        10.2,
        paleta["ouro_escuro"],
        2.0,
    )

    # Nome da capela (reduz a fonte se for muito comprido)
    tam_capela = 19.0
    while (
        tam_capela > 11.0
        and pdfmetrics.stringWidth(capela_limpa, f_titulo, tam_capela) > 560
    ):
        tam_capela -= 0.5
    c.setFont(f_titulo, tam_capela)
    c.setFillColor(paleta["primaria"])
    c.drawCentredString(centro_x, y_capela, capela_limpa)

    c.setStrokeColor(paleta["ouro"])
    c.setLineWidth(0.7)
    c.line(centro_x - 165, y_divisor, centro_x - 18, y_divisor)
    c.line(centro_x + 18, y_divisor, centro_x + 165, y_divisor)
    _losango(c, centro_x, y_divisor, 3.6, paleta["ouro"])

    c.setFont(f_titulo, 30)
    c.setFillColor(paleta["primaria_escura"])
    c.drawCentredString(centro_x, y_certificado, "CERTIFICADO")

    _desenhar_texto_espacado(
        c,
        "DE PARTICIPAÇÃO E DEDICAÇÃO",
        centro_x,
        y_subtitulo,
        f_negrito,
        9.6,
        paleta["ouro_escuro"],
        1.6,
    )

    # ------------------------------------------------------ foto e conteúdo
    # Foto circular de 210 pt (raio 105) com borda esquerda em x = 75 pt,
    # centralizada verticalmente entre o cabeçalho e o rodapé.
    topo_corpo = y_subtitulo - 22.0
    # Mantém uma folga acima da data do rodapé (linha de base em y = 130).
    base_corpo = 146.0
    cy_foto = (topo_corpo + base_corpo) / 2.0
    cx_foto = FOTO_MARGEM_ESQUERDA_PT + FOTO_RAIO_PT
    _desenhar_foto(
        c,
        foto,
        nome_limpo,
        cx=cx_foto,
        cy=cy_foto,
        raio=FOTO_RAIO_PT,
        paleta=paleta,
    )

    cx_texto = CX_TEXTO_CERTIFICADO_PT
    largura_texto = LARGURA_TEXTO_CERTIFICADO_PT

    if coordenacao:
        linha_corpo1 = (
            "dedicou-se com fidelidade à coordenação da Pastoral dos Coroinhas,"
        )
        linha_corpo2 = (
            f"acompanhando a pastoral há {tempo_pastoral} nesta comunidade,"
            if tempo_pastoral
            else None
        )
        linha_corpo3 = (
            "orientando os coroinhas com fé, alegria e espírito de serviço."
        )
    elif cerimoniario:
        linha_corpo1 = (
            "serviu com dedicação como Cerimoniário na Pastoral dos Coroinhas,"
        )
        linha_corpo2 = (
            f"servindo fielmente há {tempo_pastoral} nesta comunidade,"
            if tempo_pastoral
            else None
        )
        linha_corpo3 = (
            "participando das celebrações com fé, alegria e espírito de serviço."
        )
    else:
        linha_corpo1 = "serviu com dedicação à Pastoral dos Coroinhas,"
        linha_corpo2 = (
            f"servindo fielmente há {tempo_pastoral} nesta comunidade,"
            if tempo_pastoral
            else None
        )
        linha_corpo3 = (
            "participando das celebrações com fé, alegria e espírito de serviço."
        )
    linhas_corpo = [
        linha for linha in (linha_corpo1, linha_corpo2, linha_corpo3) if linha
    ]

    # Medidas do bloco de texto para centralizá-lo no eixo horizontal livre à
    # direita da foto (x = 545 pt) e verticalmente no centro da foto. Quando o
    # nome ocupa duas linhas ou há muitas medalhas, o bloco é compactado
    # proporcionalmente para caber entre o cabeçalho e a data do rodapé. Com a
    # logo no rodapé centralizado, reserva-se a faixa acima da data para ela.
    logo_no_rodape = tem_logo and posicao_logo == LOGO_RODAPE_CENTRALIZADO
    base_texto = base_corpo
    if logo_no_rodape:
        base_texto = min(
            max(base_corpo, 146.0 + logo_altura + 10.0), topo_corpo - 100.0
        )
    centro_texto = (
        (topo_corpo + base_texto) / 2.0 if logo_no_rodape else cy_foto
    )
    altura_disponivel = max(120.0, topo_corpo - base_texto)

    def _metricas_bloco(escala: float) -> dict[str, Any]:
        nome_linhas, nome_tam = _calcular_texto_ajustado(
            nome_limpo,
            f_titulo,
            largura_texto,
            28.0 * escala,
            max(11.0, 14.0 * escala),
            2,
        )
        tam_intro = 11.5 * escala
        tam_corpo = 11.2 * escala
        espaco_corpo = 16.0 * escala
        tam_selo = 13.0 * escala
        altura_selo = 31.0 * escala
        ascent_nome = nome_tam * 0.76
        descent_nome = nome_tam * 0.24
        altura_linha_nome = nome_tam * 1.16
        altura_nome = (
            ascent_nome
            + (len(nome_linhas) - 1) * altura_linha_nome
            + descent_nome
        )
        ascent_corpo = tam_corpo * 0.76
        descent_corpo = tam_corpo * 0.24
        altura_corpo = (
            ascent_corpo
            + (len(linhas_corpo) - 1) * espaco_corpo
            + descent_corpo
        )
        altura_medalhas = _medir_bloco_medalhas(
            medalhas, largura_texto, escala
        )
        gap_intro_nome = 10.0 * escala
        gap_nome_corpo = 16.0 * escala
        gap_corpo_selo = 16.0 * escala
        gap_selo_medalhas = 16.0 * escala
        altura_bloco = (
            tam_intro
            + gap_intro_nome
            + altura_nome
            + gap_nome_corpo
            + altura_corpo
            + gap_corpo_selo
            + altura_selo
            + gap_selo_medalhas
            + altura_medalhas
        )
        return {
            "nome_linhas": nome_linhas,
            "nome_tam": nome_tam,
            "ascent_nome": ascent_nome,
            "descent_nome": descent_nome,
            "altura_linha_nome": altura_linha_nome,
            "tam_intro": tam_intro,
            "tam_corpo": tam_corpo,
            "espaco_corpo": espaco_corpo,
            "ascent_corpo": ascent_corpo,
            "descent_corpo": descent_corpo,
            "tam_selo": tam_selo,
            "altura_selo": altura_selo,
            "gap_intro_nome": gap_intro_nome,
            "gap_nome_corpo": gap_nome_corpo,
            "gap_corpo_selo": gap_corpo_selo,
            "gap_selo_medalhas": gap_selo_medalhas,
            "altura_bloco": altura_bloco,
        }

    escala = 1.0
    metricas = _metricas_bloco(escala)
    if metricas["altura_bloco"] > altura_disponivel:
        escala = max(0.6, altura_disponivel / metricas["altura_bloco"])
        metricas = _metricas_bloco(escala)

    cursor = centro_texto + metricas["altura_bloco"] / 2.0
    tam_intro = metricas["tam_intro"]
    ascent_intro = tam_intro * 0.76
    descent_intro = tam_intro * 0.24
    ascent_nome = metricas["ascent_nome"]
    descent_nome = metricas["descent_nome"]
    altura_linha_nome = metricas["altura_linha_nome"]
    nome_linhas = metricas["nome_linhas"]
    tam_corpo = metricas["tam_corpo"]
    ascent_corpo = metricas["ascent_corpo"]
    descent_corpo = metricas["descent_corpo"]
    espaco_corpo = metricas["espaco_corpo"]
    altura_selo = metricas["altura_selo"]
    tam_selo = metricas["tam_selo"]

    c.setFont(f_regular, tam_intro)
    c.setFillColor(paleta["cinza"])
    y_intro = cursor - ascent_intro
    c.drawCentredString(cx_texto, y_intro, "Certificamos que")
    cursor = y_intro - descent_intro - metricas["gap_intro_nome"]

    y_nome = cursor - ascent_nome
    _desenhar_texto_ajustado(
        c,
        nome_limpo,
        cx_texto,
        y_nome,
        largura_texto,
        f_titulo,
        paleta["primaria"],
        tamanho_max=28.0 * escala,
        tamanho_min=max(11.0, 14.0 * escala),
        max_linhas=2,
        fator_linha=1.16,
    )
    cursor = (
        y_nome
        - (len(nome_linhas) - 1) * altura_linha_nome
        - descent_nome
        - metricas["gap_nome_corpo"]
    )

    c.setFont(f_regular, tam_corpo)
    c.setFillColor(paleta["tinta"])
    y_corpo = cursor - ascent_corpo
    for indice_linha, linha in enumerate(linhas_corpo):
        c.drawCentredString(
            cx_texto, y_corpo - indice_linha * espaco_corpo, linha
        )
    y_ultimo_corpo = y_corpo - (len(linhas_corpo) - 1) * espaco_corpo
    cursor = y_ultimo_corpo - descent_corpo - metricas["gap_corpo_selo"]

    # Selo com o total de missas servidas (ou serviços de coordenação)
    if coordenacao:
        texto_total = (
            f"{total} serviço de coordenação"
            if total == 1
            else f"{total} serviços de coordenação"
        )
    else:
        texto_total = (
            f"{total} missa servida" if total == 1 else f"{total} missas servidas"
        )
    c.setFont(f_negrito, tam_selo)
    largura_texto_total = pdfmetrics.stringWidth(texto_total, f_negrito, tam_selo)
    largura_selo = max(
        210.0 * escala, largura_texto_total + 52.0 * escala
    )
    centro_selo_y = cursor - altura_selo / 2.0
    c.setFillColor(paleta["ouro_claro"])
    c.setStrokeColor(paleta["ouro"])
    c.setLineWidth(1.1)
    c.roundRect(
        cx_texto - largura_selo / 2.0,
        centro_selo_y - altura_selo / 2.0,
        largura_selo,
        altura_selo,
        altura_selo / 2.0,
        fill=1,
        stroke=1,
    )
    c.setFillColor(paleta["primaria"])
    c.setFont(f_negrito, tam_selo)
    c.drawCentredString(
        cx_texto, centro_selo_y - 4.6 * escala, texto_total
    )
    cursor = cursor - altura_selo - metricas["gap_selo_medalhas"]

    # Medalhas conquistadas
    y_medalhas_titulo = cursor - 10.0 * escala * 0.76
    _desenhar_medalhas(
        c,
        medalhas,
        cx_texto,
        y_medalhas_titulo,
        largura_max=largura_texto,
        paleta=paleta,
        escala=escala,
    )

    # ------------------------------------------------------------ assinaturas
    data_extenso = f"{emissao.day} de {_MESES[emissao.month - 1]} de {emissao.year}"
    c.setFont(f_regular, 8.8)
    c.setFillColor(paleta["cinza"])
    c.drawCentredString(
        centro_x, 130, f"{capela_limpa}, {data_extenso}."
    )

    # Assinaturas: esquerda Pároco (ou nome digitado), centro Coordenador
    # Geral da Pastoral, direita Coordenador(a) da Pastoral (ou nome digitado).
    assinaturas = (
        (160.0, "Pároco", f_negrito, 9.6, paroco_limpo),
        (
            421.0,
            "Coordenador Geral da Pastoral",
            f_regular,
            9.2,
            "",
        ),
        (
            682.0,
            "Coordenador(a) da Pastoral",
            f_regular,
            9.2,
            coordenador_limpo,
        ),
    )
    c.setStrokeColor(paleta["primaria"])
    c.setLineWidth(0.8)
    for x, rotulo, fonte, tamanho, nome_assinatura in assinaturas:
        c.line(x - 90, 104, x + 90, 104)
        if nome_assinatura:
            _desenhar_texto_ajustado(
                c,
                nome_assinatura,
                x,
                91.0,
                174.0,
                f_negrito,
                paleta["primaria"],
                tamanho_max=9.8,
                tamanho_min=7.0,
                max_linhas=1,
            )
            c.setFont(fonte, 8.0)
            c.setFillColor(paleta["primaria"])
            c.drawCentredString(x, 79, rotulo)
        else:
            _desenhar_texto_ajustado(
                c,
                rotulo,
                x,
                90.0,
                174.0,
                fonte,
                paleta["primaria"],
                tamanho_max=tamanho,
                tamanho_min=7.0,
                max_linhas=1,
            )

    # Pequeno detalhe litúrgico no rodapé central
    _losango(c, centro_x, 58, 3.2, paleta["ouro"])
    c.setStrokeColor(paleta["ouro"])
    c.setLineWidth(0.5)
    c.line(centro_x - 70, 58, centro_x - 12, 58)
    c.line(centro_x + 12, 58, centro_x + 70, 58)

    c.showPage()
    c.save()
    return buffer.getvalue()


def renderizar_certificado_png(pdf_bytes: bytes, dpi: int = 110) -> bytes:
    """Renderiza a primeira página do PDF do certificado como PNG (PyMuPDF).

    Usado para exibir a pré-visualização visual da folha A4 na interface antes
    do download. Devolve os bytes de uma imagem PNG.
    """
    if not pdf_bytes:
        raise ValueError("PDF vazio para pré-visualização.")
    import pymupdf

    documento = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    try:
        if documento.page_count < 1:
            raise ValueError("O PDF não possui páginas para pré-visualizar.")
        pagina = documento.load_page(0)
        pixmap = pagina.get_pixmap(dpi=dpi, alpha=False)
        return pixmap.tobytes("png")
    finally:
        documento.close()


def gerar_zip_certificados(
    itens: list[dict[str, Any]],
    *,
    capela: str = CAPELA_PADRAO,
    data_emissao: Any = None,
    modelo: str = MODELO_PADRAO,
    nome_paroco: str | None = None,
    nome_coordenador: str | None = None,
    logo: Any = None,
    logo_posicao: str = POSICAO_LOGO_PADRAO,
    tamanho_logo: float = LOGO_TAMANHO_PADRAO,
    ajuste_vertical_logo: float = LOGO_AJUSTE_PADRAO,
) -> bytes:
    """Gera um ZIP com um PDF individual para cada item (coroinha).

    Cada item aceita as chaves ``nome``, ``total_servidas`` (ou ``serviu``),
    ``medalhas``, ``foto``, ``data_ingresso`` e ``cargo``. Nomes de arquivo duplicados
    recebem um sufixo numérico (``_2``, ``_3``...) para não se sobrescreverem.
    ``logo`` (opcional), ``logo_posicao``, ``tamanho_logo`` e
    ``ajuste_vertical_logo`` são repassados para todos os certificados do ZIP.
    """
    if not itens:
        raise ValueError("Nenhum coroinha informado para gerar os certificados.")
    buffer = io.BytesIO()
    usados: set[str] = set()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for item in itens:
            nome = str(item.get("nome") or "Coroinha")
            arquivo_base = nome_arquivo_certificado(nome)
            arquivo = arquivo_base
            contador = 1
            while arquivo in usados:
                contador += 1
                arquivo = f"{arquivo_base[:-4]}_{contador}.pdf"
            usados.add(arquivo)
            total = item.get("total_servidas", item.get("serviu", 0))
            pdf = gerar_certificado_pdf(
                nome=nome,
                total_servidas=total,
                medalhas=item.get("medalhas"),
                foto=item.get("foto"),
                capela=capela,
                data_emissao=data_emissao,
                data_ingresso=item.get("data_ingresso"),
                modelo=modelo,
                nome_paroco=nome_paroco,
                nome_coordenador=nome_coordenador,
                logo=logo,
                cargo=item.get("cargo"),
                logo_posicao=logo_posicao,
                tamanho_logo=tamanho_logo,
                ajuste_vertical_logo=ajuste_vertical_logo,
            )
            zf.writestr(arquivo, pdf)
    return buffer.getvalue()


def nome_arquivo_zip_certificados(
    modelo: str = MODELO_PADRAO, data_emissao: Any = None
) -> str:
    """Nome seguro do ZIP de certificados, ex.: ``certificados_classico_20261230.zip``."""
    emissao = _parse_data(data_emissao)
    chave = str(modelo or MODELO_PADRAO).strip().lower()
    if chave not in MODELOS_CERTIFICADO:
        chave = MODELO_PADRAO
    return f"certificados_{chave}_{emissao.strftime('%Y%m%d')}.zip"
