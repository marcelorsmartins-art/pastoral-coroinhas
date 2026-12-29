# -*- coding: utf-8 -*-
"""Criador de Avatar de Coroinha (Pillow/PIL).

Oferece duas opções:

1. **Ilustração Rápida (Instantâneo)** — avatar vetorial desenhado com Pillow,
   em PNG 512×512 com fundo circular suave, gerado na hora e sem internet.
   O usuário escolhe:

   - Estilo/Gênero: Menino (Coroinha) ou Menina (Cerimoniária/Coroinha);
   - Tom de pele: Claro, Médio Claro, Pardo, Moreno ou Negro;
   - Cabelo: Curto, Comprido Liso, Comprido Encaracolado, Cacheado Médio,
     Com Tranças ou Preso/Coque;
   - Cor do cabelo: Preto, Castanho Escuro, Castanho Claro, Loiro ou Ruivo;
   - Vestimenta litúrgica: Batina Vermelha/Preta com Sobrepeliz Branca ou
     Túnica Branca com Cordão Dourado/Verde/Roxo;
   - Expressão: Sorriso alegre ou Sorriso sereno, com opção de cruz dourada no
     peito e de óculos redondos.

2. **Estilo 3D Animação (Disney/Pixar)** — gera um retrato 3D caricato usando a
   API pública e gratuita do Pollinations.ai (``gerar_avatar_3d_ia``), com as
   mesmas opções traduzidas para um prompt em inglês.

O módulo não depende de Streamlit nem do banco: a interface gera a prévia em
tempo real e salva os bytes PNG no bucket ``fotos`` do Supabase (ou em
``fotos_coroinhas/`` no modo local).
"""

from __future__ import annotations

import io
import math
import random
import unicodedata
from typing import Any
from urllib.parse import quote

import requests
from PIL import Image, ImageDraw, ImageOps

TAMANHO_AVATAR = 512
_SUPERSAMPLE = 2
_LADO = TAMANHO_AVATAR * _SUPERSAMPLE

POLLINATIONS_URL = "https://image.pollinations.ai/prompt/"
TIMEOUT_AVATAR_3D = 30

AVATAR_RAPIDO = "🎨 Ilustração Rápida (Instantâneo)"
AVATAR_3D = "✨ Estilo 3D Animação (Disney/Pixar)"
MODOS_AVATAR: tuple[str, str] = (AVATAR_RAPIDO, AVATAR_3D)


class ErroAvatarIA(RuntimeError):
    """Erro amigável ao gerar o avatar 3D pela API do Pollinations.ai."""


# ---------------------------------------------------------------------------
# Opções oferecidas na interface (rótulos em português)
# ---------------------------------------------------------------------------

ESTILOS_GENERO: tuple[str, ...] = (
    "Menino (Coroinha)",
    "Menina (Cerimoniária/Coroinha)",
)

TONS_PELE: tuple[str, ...] = (
    "Claro",
    "Médio Claro",
    "Pardo",
    "Moreno",
    "Negro",
)

ESTILOS_CABELO: tuple[str, ...] = (
    "Curto",
    "Comprido Liso",
    "Comprido Encaracolado",
    "Cacheado Médio",
    "Com Tranças",
    "Preso/Coque",
)

CORES_CABELO: tuple[str, ...] = (
    "Preto",
    "Castanho Escuro",
    "Castanho Claro",
    "Loiro",
    "Ruivo",
)

VESTIMENTAS: tuple[str, ...] = (
    "Batina Vermelha com Sobrepeliz Branca",
    "Batina Preta com Sobrepeliz Branca",
    "Túnica Branca com Cordão Dourado",
    "Túnica Branca com Cordão Verde",
    "Túnica Branca com Cordão Roxo",
)

EXPRESSOES: tuple[str, ...] = (
    "Sorriso alegre",
    "Sorriso sereno",
)

OPCOES_PADRAO: dict[str, Any] = {
    "estilo": ESTILOS_GENERO[0],
    "tom_pele": "Médio Claro",
    "estilo_cabelo": "Curto",
    "cor_cabelo": "Castanho Escuro",
    "vestimenta": VESTIMENTAS[0],
    "expressao": EXPRESSOES[0],
    "cruz": True,
    "usa_oculos": False,
}

# ---------------------------------------------------------------------------
# Paletas
# ---------------------------------------------------------------------------

_PELE: dict[str, dict[str, tuple[int, int, int]]] = {
    "Claro": {
        "base": (252, 224, 198),
        "sombra": (234, 192, 160),
        "contorno": (206, 158, 126),
        "blush": (246, 168, 160),
        "boca": (168, 74, 78),
    },
    "Médio Claro": {
        "base": (244, 205, 170),
        "sombra": (224, 172, 134),
        "contorno": (194, 138, 102),
        "blush": (238, 154, 136),
        "boca": (158, 68, 70),
    },
    "Pardo": {
        "base": (216, 165, 120),
        "sombra": (190, 132, 90),
        "contorno": (156, 102, 66),
        "blush": (212, 128, 104),
        "boca": (136, 58, 56),
    },
    "Moreno": {
        "base": (176, 122, 82),
        "sombra": (146, 94, 58),
        "contorno": (112, 68, 42),
        "blush": (168, 94, 72),
        "boca": (110, 46, 44),
    },
    "Negro": {
        "base": (118, 78, 54),
        "sombra": (92, 56, 36),
        "contorno": (64, 38, 24),
        "blush": (126, 66, 52),
        "boca": (84, 36, 34),
    },
}

_CABELO: dict[str, dict[str, tuple[int, int, int]]] = {
    "Preto": {
        "base": (34, 29, 30),
        "escuro": (18, 15, 16),
        "brilho": (86, 76, 76),
    },
    "Castanho Escuro": {
        "base": (78, 50, 34),
        "escuro": (52, 32, 20),
        "brilho": (132, 92, 60),
    },
    "Castanho Claro": {
        "base": (150, 102, 62),
        "escuro": (112, 72, 40),
        "brilho": (198, 150, 98),
    },
    "Loiro": {
        "base": (228, 190, 102),
        "escuro": (184, 144, 66),
        "brilho": (250, 228, 164),
    },
    "Ruivo": {
        "base": (182, 82, 34),
        "escuro": (136, 54, 20),
        "brilho": (232, 134, 68),
    },
}

_VESTIMENTAS: dict[str, dict[str, Any]] = {
    "Batina Vermelha com Sobrepeliz Branca": {
        "tipo": "batina",
        "base": (178, 38, 46),
        "sombra": (136, 22, 30),
        "contorno": (100, 14, 22),
    },
    "Batina Preta com Sobrepeliz Branca": {
        "tipo": "batina",
        "base": (48, 48, 56),
        "sombra": (30, 30, 38),
        "contorno": (16, 16, 20),
    },
    "Túnica Branca com Cordão Dourado": {
        "tipo": "tunica",
        "base": (250, 247, 239),
        "sombra": (232, 226, 210),
        "contorno": (204, 194, 174),
        "cordao": (201, 160, 36),
        "cordao_escuro": (138, 102, 16),
        "cordao_claro": (244, 216, 120),
    },
    "Túnica Branca com Cordão Verde": {
        "tipo": "tunica",
        "base": (250, 247, 239),
        "sombra": (232, 226, 210),
        "contorno": (204, 194, 174),
        "cordao": (44, 126, 58),
        "cordao_escuro": (26, 86, 38),
        "cordao_claro": (124, 194, 130),
    },
    "Túnica Branca com Cordão Roxo": {
        "tipo": "tunica",
        "base": (250, 247, 239),
        "sombra": (232, 226, 210),
        "contorno": (204, 194, 174),
        "cordao": (106, 60, 154),
        "cordao_escuro": (70, 36, 108),
        "cordao_claro": (164, 124, 210),
    },
}

_OURO = (214, 170, 44)
_OURO_ESCURO = (148, 106, 20)
_OURO_CLARO = (250, 226, 140)

# Alias aceitos para normalizar valores vindos da interface, sessão ou testes.
_ALIASES: dict[str, dict[str, str]] = {
    "estilo": {
        "menino": ESTILOS_GENERO[0],
        "coroinha": ESTILOS_GENERO[0],
        "menino (coroinha)": ESTILOS_GENERO[0],
        "boy": ESTILOS_GENERO[0],
        "menina": ESTILOS_GENERO[1],
        "cerimoniaria": ESTILOS_GENERO[1],
        "menina (cerimoniaria/coroinha)": ESTILOS_GENERO[1],
        "girl": ESTILOS_GENERO[1],
    },
    "estilo_cabelo": {
        "curto": "Curto",
        "comprido liso": "Comprido Liso",
        "longo": "Comprido Liso",
        "comprido": "Comprido Liso",
        "liso": "Comprido Liso",
        "comprido encaracolado": "Comprido Encaracolado",
        "comprido cacheado": "Comprido Encaracolado",
        "encaracolado": "Comprido Encaracolado",
        "longo cacheado": "Comprido Encaracolado",
        "longo encaracolado": "Comprido Encaracolado",
        "cacheado medio": "Cacheado Médio",
        "cacheado": "Cacheado Médio",
        "medio cacheado": "Cacheado Médio",
        "cacheado curto": "Cacheado Médio",
        "com trancas": "Com Tranças",
        "com tranças": "Com Tranças",
        "trancas": "Com Tranças",
        "tranças": "Com Tranças",
        "tranca": "Com Tranças",
        "trança": "Com Tranças",
        "preso": "Preso/Coque",
        "coque": "Preso/Coque",
        "preso/coque": "Preso/Coque",
        "preso / coque": "Preso/Coque",
    },
    "vestimenta": {
        "batina vermelha": "Batina Vermelha com Sobrepeliz Branca",
        "vermelha": "Batina Vermelha com Sobrepeliz Branca",
        "batina preta": "Batina Preta com Sobrepeliz Branca",
        "preta": "Batina Preta com Sobrepeliz Branca",
        "tunica dourada": "Túnica Branca com Cordão Dourado",
        "dourado": "Túnica Branca com Cordão Dourado",
        "dourada": "Túnica Branca com Cordão Dourado",
        "tunica verde": "Túnica Branca com Cordão Verde",
        "verde": "Túnica Branca com Cordão Verde",
        "tunica roxa": "Túnica Branca com Cordão Roxo",
        "roxo": "Túnica Branca com Cordão Roxo",
        "roxa": "Túnica Branca com Cordão Roxo",
    },
    "expressao": {
        "alegre": "Sorriso alegre",
        "sorriso alegre": "Sorriso alegre",
        "sereno": "Sorriso sereno",
        "sorriso sereno": "Sorriso sereno",
    },
}


def _sem_acento(texto: Any) -> str:
    base = unicodedata.normalize("NFKD", str(texto or ""))
    return "".join(c for c in base if not unicodedata.combining(c)).strip().casefold()


def _normalizar(opcao: Any, opcoes: tuple[str, ...], padrao: str, chave: str) -> str:
    texto = _sem_acento(opcao)
    if not texto:
        return padrao
    for item in opcoes:
        if _sem_acento(item) == texto:
            return item
    alias = _ALIASES.get(chave, {}).get(texto)
    if alias in opcoes:
        return alias
    return padrao


def _normalizar_cruz(valor: Any) -> bool:
    if isinstance(valor, str):
        return _sem_acento(valor) not in ("", "0", "false", "nao", "off", "no")
    return bool(valor)


def _normalizar_booleano(valor: Any) -> bool:
    return _normalizar_cruz(valor)


# ---------------------------------------------------------------------------
# Helpers de desenho (coordenadas em espaço 512, ampliadas por _SUPERSAMPLE)
# ---------------------------------------------------------------------------

def _b(x1: float, y1: float, x2: float, y2: float) -> tuple[float, float, float, float]:
    return (x1 * _SUPERSAMPLE, y1 * _SUPERSAMPLE, x2 * _SUPERSAMPLE, y2 * _SUPERSAMPLE)


def _p(x: float, y: float) -> tuple[float, float]:
    return (x * _SUPERSAMPLE, y * _SUPERSAMPLE)


def _w(valor: float) -> int:
    return max(1, int(round(valor * _SUPERSAMPLE)))


def _circulo(
    d: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    raio: float,
    *,
    fill: Any = None,
    outline: Any = None,
    width: float = 0,
) -> None:
    d.ellipse(
        _b(cx - raio, cy - raio, cx + raio, cy + raio),
        fill=fill,
        outline=outline,
        width=_w(width) if outline else 0,
    )


def _elipse(
    d: ImageDraw.ImageDraw,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    *,
    fill: Any = None,
    outline: Any = None,
    width: float = 0,
) -> None:
    d.ellipse(
        _b(x1, y1, x2, y2),
        fill=fill,
        outline=outline,
        width=_w(width) if outline else 0,
    )


def _rrect(
    d: ImageDraw.ImageDraw,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    raio: float,
    *,
    fill: Any = None,
    outline: Any = None,
    width: float = 0,
) -> None:
    d.rounded_rectangle(
        _b(x1, y1, x2, y2),
        radius=raio * _SUPERSAMPLE,
        fill=fill,
        outline=outline,
        width=_w(width) if outline else 0,
    )


def _linha(
    d: ImageDraw.ImageDraw,
    pontos: list[tuple[float, float]],
    cor: Any,
    largura: float,
) -> None:
    d.line(
        [_p(x, y) for x, y in pontos],
        fill=cor,
        width=_w(largura),
        joint="curve",
    )
    ponta = max(1.0, largura / 2.0)
    for x, y in (pontos[0], pontos[-1]):
        _circulo(d, x, y, ponta, fill=cor)


def _arco(
    d: ImageDraw.ImageDraw,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    inicio: float,
    fim: float,
    cor: Any,
    largura: float,
) -> None:
    d.arc(
        _b(x1, y1, x2, y2),
        start=inicio,
        end=fim,
        fill=cor,
        width=_w(largura),
    )


def _poligono(
    d: ImageDraw.ImageDraw,
    pontos: list[tuple[float, float]],
    *,
    fill: Any = None,
    outline: Any = None,
    width: float = 0,
) -> None:
    d.polygon(
        [_p(x, y) for x, y in pontos],
        fill=fill,
        outline=outline,
        width=_w(width) if outline else 1,
    )


def _bezier(
    p0: tuple[float, float],
    p1: tuple[float, float],
    p2: tuple[float, float],
    passos: int = 28,
) -> list[tuple[float, float]]:
    pontos: list[tuple[float, float]] = []
    for indice in range(passos + 1):
        t = indice / passos
        u = 1.0 - t
        x = u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0]
        y = u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1]
        pontos.append((x, y))
    return pontos


def _estrela(
    d: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    raio: float,
    cor: tuple[int, int, int, int],
) -> None:
    """Pequeno brilho de quatro pontas (diamante côncavo)."""
    pontos: list[tuple[float, float]] = []
    for indice in range(8):
        angulo = indice * math.pi / 4.0
        r = raio if indice % 2 == 0 else raio * 0.34
        pontos.append((cx + r * math.cos(angulo), cy + r * math.sin(angulo)))
    _poligono(d, pontos, fill=cor)


# ---------------------------------------------------------------------------
# Fundo circular suave
# ---------------------------------------------------------------------------

def _fundo() -> Image.Image:
    topo = (224, 238, 252)
    base = (253, 242, 226)
    gradiente = Image.new("RGB", (_LADO, _LADO), base)
    gd = ImageDraw.Draw(gradiente)
    for y in range(_LADO):
        t = y / max(1, _LADO - 1)
        cor = tuple(int(topo[i] + (base[i] - topo[i]) * t) for i in range(3))
        gd.line([(0, y), (_LADO, y)], fill=cor)
    imagem = gradiente.convert("RGBA")

    # Círculo principal suave (halo claro) e anel delicado.
    camada = Image.new("RGBA", (_LADO, _LADO), (0, 0, 0, 0))
    cd = ImageDraw.Draw(camada)
    _circulo(cd, 256, 268, 232, fill=(255, 255, 255, 92))
    _circulo(cd, 256, 268, 224, fill=(255, 252, 244, 78))
    _circulo(cd, 256, 268, 236, outline=(255, 255, 255, 170), width=5)
    _circulo(cd, 256, 268, 218, outline=(255, 236, 196, 130), width=3)
    imagem = Image.alpha_composite(imagem, camada)

    # Brilhos discretos ao redor.
    brilhos = Image.new("RGBA", (_LADO, _LADO), (0, 0, 0, 0))
    bd = ImageDraw.Draw(brilhos)
    for cx, cy, raio, cor in (
        (88, 112, 13, (255, 255, 255, 205)),
        (424, 102, 11, (255, 244, 200, 210)),
        (446, 206, 8, (255, 255, 255, 185)),
        (70, 232, 9, (255, 244, 200, 200)),
        (118, 74, 6, (255, 232, 170, 190)),
        (410, 72, 7, (255, 255, 255, 190)),
    ):
        _estrela(bd, cx, cy, raio, cor)
    return Image.alpha_composite(imagem, brilhos)


# ---------------------------------------------------------------------------
# Cabelo (parte de trás)
# ---------------------------------------------------------------------------

def _cabelo_atras(
    base: Image.Image,
    *,
    estilo_cabelo: str,
    estilo: str,
    cabelo: dict[str, tuple[int, int, int]],
) -> Image.Image:
    camada = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(camada)
    cor, escuro, brilho = cabelo["base"], cabelo["escuro"], cabelo["brilho"]

    if estilo_cabelo == "Comprido Liso":
        # Massa de cabelo atrás da cabeça.
        _elipse(d, 158, 108, 354, 338, fill=cor, outline=escuro, width=4)
        # Mechas laterais compridas caindo atrás dos ombros.
        _rrect(d, 140, 196, 206, 430, 33, fill=cor, outline=escuro, width=4)
        _rrect(d, 306, 196, 372, 430, 33, fill=cor, outline=escuro, width=4)
    elif estilo_cabelo == "Comprido Encaracolado":
        # Massa longa e volumosa de cachos caindo atrás dos ombros.
        _elipse(d, 146, 102, 366, 424, fill=cor, outline=escuro, width=4)
        cachos = (
            (212, 112, 28), (256, 102, 31), (300, 112, 28),
            (170, 138, 28), (342, 138, 28),
            (142, 178, 28), (370, 178, 28),
            (128, 228, 28), (384, 228, 28),
            (124, 282, 28), (388, 282, 28),
            (130, 336, 27), (382, 336, 27),
            (146, 386, 25), (366, 386, 25),
            (172, 420, 23), (340, 420, 23),
        )
        for cx, cy, raio in cachos:
            _circulo(d, cx, cy, raio, fill=cor, outline=escuro, width=4)
            _arco(
                d, cx - raio * 0.52, cy - raio * 0.52, cx + raio * 0.52, cy + raio * 0.52,
                200, 305, brilho, 3.5,
            )
    elif estilo_cabelo == "Cacheado Médio":
        # Volumes de cachos ao redor da cabeça.
        cachos = (
            (180, 138, 30), (212, 108, 31), (256, 96, 33), (300, 108, 31),
            (332, 138, 30), (160, 184, 26), (352, 184, 26), (168, 232, 23),
            (344, 232, 23),
        )
        for cx, cy, raio in cachos:
            _circulo(d, cx, cy, raio, fill=cor, outline=escuro, width=4)
            _arco(
                d, cx - raio * 0.52, cy - raio * 0.52, cx + raio * 0.52, cy + raio * 0.52,
                200, 300, brilho, 3.5,
            )
    elif estilo_cabelo == "Com Tranças":
        # Base do cabelo atrás da cabeça; as tranças ficam à frente dos ombros.
        _elipse(d, 168, 108, 344, 296, fill=cor, outline=escuro, width=4)
    elif estilo_cabelo == "Preso/Coque":
        # Coque preso no topo da cabeça.
        _circulo(d, 256, 86, 34, fill=cor, outline=escuro, width=4)
        _arco(d, 232, 62, 280, 110, 190, 320, brilho, 4)
        _arco(d, 240, 70, 272, 102, 10, 150, escuro, 3)
        # Faixa/elástico do coque.
        _rrect(d, 236, 110, 276, 124, 6, fill=escuro)
        if estilo == ESTILOS_GENERO[1]:
            _rrect(d, 238, 112, 274, 120, 4, fill=_OURO)

    return _colar(base, camada)


def _cabelo_frente_laterais(
    base: Image.Image,
    *,
    estilo_cabelo: str,
    estilo: str,
    cabelo: dict[str, tuple[int, int, int]],
) -> Image.Image:
    """Mechas e tranças que caem à frente dos ombros."""
    if estilo_cabelo not in ("Comprido Liso", "Comprido Encaracolado", "Com Tranças"):
        return base
    camada = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(camada)
    cor, escuro, brilho = cabelo["base"], cabelo["escuro"], cabelo["brilho"]

    if estilo_cabelo == "Comprido Liso":
        _rrect(d, 154, 214, 204, 416, 25, fill=cor, outline=escuro, width=4)
        _rrect(d, 308, 214, 358, 416, 25, fill=cor, outline=escuro, width=4)
        _arco(d, 166, 250, 192, 370, 100, 260, brilho, 3.5)
        _arco(d, 320, 250, 346, 370, 280, 440, brilho, 3.5)
    elif estilo_cabelo == "Comprido Encaracolado":
        # Cachos frontais volumosos descendo sobre os ombros.
        for x0, lado in ((154, -1), (358, 1)):
            for indice, (cy, raio) in enumerate(
                ((240, 24), (272, 26), (306, 26), (340, 25), (372, 23), (400, 21))
            ):
                cx = x0 + lado * (4 if indice % 2 else 0)
                _circulo(d, cx, cy, raio, fill=cor, outline=escuro, width=4)
                _arco(
                    d,
                    cx - raio * 0.52,
                    cy - raio * 0.52,
                    cx + raio * 0.52,
                    cy + raio * 0.52,
                    200,
                    305,
                    brilho,
                    3.5,
                )
    else:  # Com Tranças
        for lado, x0 in ((-1, 158), (1, 354)):
            for indice in range(7):
                cx = x0 + lado * indice * 2.2
                cy = 248 + indice * 28
                _elipse(
                    d, cx - 19, cy - 22, cx + 19, cy + 22,
                    fill=cor, outline=escuro, width=4,
                )
                # Meia-lua de brilho alternada para dar o aspecto trançado.
                if indice % 2 == 0:
                    _arco(d, cx - 11, cy - 12, cx + 11, cy + 10, 200, 320, brilho, 3.4)
                    _arco(d, cx - 10, cy - 2, cx + 12, cy + 16, 30, 130, escuro, 2.6)
                else:
                    _arco(d, cx - 11, cy - 12, cx + 11, cy + 10, 220, 340, brilho, 3.4)
                    _arco(d, cx - 12, cy - 16, cx + 10, cy + 2, 210, 310, escuro, 2.6)

            # Elástico dourado e ponta felpuda da trança.
            cx_fim = x0 + lado * 6 * 2.2
            cy_fim = 248 + 6 * 28 + 22
            _rrect(
                d, cx_fim - 16, cy_fim - 4, cx_fim + 16, cy_fim + 10, 5,
                fill=_OURO, outline=_OURO_ESCURO, width=2.2,
            )
            _linha(d, [(cx_fim - 6, cy_fim + 10), (cx_fim - 9, cy_fim + 40)], cor, 8)
            _linha(d, [(cx_fim, cy_fim + 10), (cx_fim, cy_fim + 44)], cor, 8)
            _linha(d, [(cx_fim + 6, cy_fim + 10), (cx_fim + 9, cy_fim + 40)], cor, 8)
            _circulo(d, cx_fim - 9, cy_fim + 42, 4.5, fill=escuro)
            _circulo(d, cx_fim, cy_fim + 46, 4.5, fill=escuro)
            _circulo(d, cx_fim + 9, cy_fim + 42, 4.5, fill=escuro)

    return _colar(base, camada)


def _colar(base: Image.Image, camada: Image.Image) -> Image.Image:
    return Image.alpha_composite(base, camada)


# ---------------------------------------------------------------------------
# Torso e vestimenta litúrgica
# ---------------------------------------------------------------------------

def _desenhar_torso(
    base: Image.Image,
    *,
    vestimenta: dict[str, Any],
    estilo: str,
    cruz: bool,
) -> Image.Image:
    camada = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(camada)
    base_cor = vestimenta["base"]
    sombra = vestimenta["sombra"]
    contorno = vestimenta["contorno"]

    # Silhueta ombros/torso.
    _elipse(d, 122, 332, 390, 612, fill=base_cor, outline=contorno, width=4)
    # Luz suave no ombro.
    _arco(d, 152, 360, 360, 560, 205, 250, sombra, 3)

    if vestimenta["tipo"] == "batina":
        # Sobrepeliz branca por cima da batina.
        branco = (252, 252, 249)
        branco_sombra = (224, 222, 214)
        branco_contorno = (198, 196, 188)
        _poligono(
            d,
            [
                (206, 334), (306, 334), (342, 362), (356, 432),
                (362, 490), (336, 502), (256, 508), (176, 502),
                (150, 490), (156, 432), (170, 362),
            ],
            fill=branco,
        )
        # Contorno suave e sombra lateral da sobrepeliz.
        _linha(d, [(206, 336), (172, 364), (158, 432), (152, 488)], branco_contorno, 4)
        _linha(d, [(306, 336), (340, 364), (354, 432), (360, 488)], branco_contorno, 4)
        _linha(d, [(152, 488), (178, 500), (256, 506), (334, 500), (360, 488)], branco_contorno, 4)
        _linha(d, [(162, 486), (184, 492), (256, 496), (328, 492), (350, 486)], branco_sombra, 2.5)
        # Pregas verticais.
        for x, topo, fundo in (
            (190, 372, 486), (220, 360, 494), (256, 356, 498),
            (292, 360, 494), (322, 372, 486),
        ):
            _linha(d, [(x, topo), (x + (x - 256) * 0.035, (topo + fundo) / 2), (x + (x - 256) * 0.07, fundo)], branco_sombra, 3)
        # Faixa rendada na barra.
        _rrect(d, 166, 484, 346, 502, 9, fill=(253, 253, 251), outline=branco_contorno, width=2.5)
        for x in range(180, 340, 20):
            _circulo(d, x, 493, 3.2, fill=branco_sombra)
        # Gola branca.
        _rrect(d, 222, 326, 290, 350, 10, fill=(253, 253, 251), outline=branco_contorno, width=2.5)
        _linha(d, [(256, 330), (256, 348)], branco_sombra, 2.5)
        # Batina aparece nas laterais/ombros.
        _linha(d, [(176, 402), (166, 478)], sombra, 3.5)
        _linha(d, [(336, 402), (346, 478)], sombra, 3.5)
    else:
        # Túnica branca: gola, pregas e cordão.
        _elipse(d, 212, 330, 300, 368, fill=(253, 251, 246), outline=contorno, width=3)
        _linha(d, [(172, 386), (160, 494)], sombra, 3.5)
        _linha(d, [(340, 386), (352, 494)], sombra, 3.5)
        _linha(d, [(194, 388), (190, 430)], sombra, 2.5)
        _linha(d, [(318, 388), (322, 430)], sombra, 2.5)
        _desenhar_cordao(d, vestimenta)

    if cruz:
        _desenhar_cruz(d)

    return _colar(base, camada)


def _desenhar_cordao(d: ImageDraw.ImageDraw, vestimenta: dict[str, Any]) -> None:
    cor = vestimenta["cordao"]
    escuro = vestimenta["cordao_escuro"]
    claro = vestimenta["cordao_claro"]

    # Duas voltas do cordão na cintura.
    for y_base, largura in ((438, 10), (452, 8)):
        pontos = _bezier((146, y_base), (256, y_base + 22), (366, y_base), 30)
        _linha(d, pontos, escuro, largura + 3)
        _linha(d, pontos, cor, largura)
        _linha(d, [(x, y - 1.5) for x, y in pontos[4:-4]], claro, 2.5)

    # Nó central.
    _circulo(d, 256, 452, 13, fill=escuro)
    _circulo(d, 256, 452, 10, fill=cor)
    _arco(d, 248, 444, 264, 460, 200, 320, claro, 3)

    # Pontas do cordão com borlas.
    for x0, x1 in ((250, 238), (262, 274)):
        pontos = _bezier((x0, 462), ((x0 + x1) / 2, 486), (x1, 506), 16)
        _linha(d, pontos, escuro, 10)
        _linha(d, pontos, cor, 7)
        _linha(d, [(x, y) for x, y in pontos[2:-1]], claro, 2)
        _circulo(d, x1, 508, 8, fill=escuro)
        _circulo(d, x1, 508, 6, fill=cor)
        _circulo(d, x1 - 2, 506, 2.2, fill=claro)


def _desenhar_cruz(d: ImageDraw.ImageDraw) -> None:
    # Corrente fina descendo da gola até a cruz.
    _linha(d, [(238, 344), (247, 354), (256, 360)], _OURO_ESCURO, 3)
    _linha(d, [(274, 344), (265, 354), (256, 360)], _OURO_ESCURO, 3)
    _linha(d, [(238, 344), (247, 354), (256, 360)], _OURO_CLARO, 1.4)
    _linha(d, [(274, 344), (265, 354), (256, 360)], _OURO_CLARO, 1.4)

    # Cruz dourada no peito.
    _rrect(d, 249.5, 359, 262.5, 401, 5.5, fill=_OURO, outline=_OURO_ESCURO, width=2.6)
    _rrect(d, 240, 368, 272, 381, 5.5, fill=_OURO, outline=_OURO_ESCURO, width=2.6)
    _rrect(d, 252.5, 363, 255.5, 396, 1.5, fill=_OURO_CLARO)
    _rrect(d, 244, 371.5, 268, 374.5, 1.5, fill=_OURO_CLARO)
    _circulo(d, 256, 358, 3.6, fill=_OURO, outline=_OURO_ESCURO, width=1.6)


# ---------------------------------------------------------------------------
# Pescoço, cabeça e rosto
# ---------------------------------------------------------------------------

def _desenhar_rosto(
    base: Image.Image,
    *,
    pele: dict[str, tuple[int, int, int]],
    cabelo: dict[str, tuple[int, int, int]],
    expressao: str,
    estilo: str,
) -> Image.Image:
    camada = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(camada)
    cor, sombra = pele["base"], pele["sombra"]
    boca = pele["boca"]
    cabelo_escuro = cabelo["escuro"]
    menina = estilo == ESTILOS_GENERO[1]

    # Sobrancelhas.
    cor_sobrancelha = cabelo_escuro if cabelo["base"] != _CABELO["Preto"]["base"] else (46, 40, 40)
    espessura = 4.6 if not menina else 4.0
    _arco(d, 202, 190, 244, 210, 202, 338, cor_sobrancelha, espessura)
    _arco(d, 268, 190, 310, 210, 202, 338, cor_sobrancelha, espessura)

    # Bochechas rosadas (ficam por baixo dos traços).
    blush = Image.new("RGBA", base.size, (0, 0, 0, 0))
    bd = ImageDraw.Draw(blush)
    _elipse(bd, 188, 247, 228, 269, fill=(*pele["blush"], 82))
    _elipse(bd, 284, 247, 324, 269, fill=(*pele["blush"], 82))
    camada = Image.alpha_composite(camada, blush)
    d = ImageDraw.Draw(camada)

    # Nariz delicado.
    _arco(d, 247, 238, 265, 255, 20, 160, sombra, 3.0)

    # Boca.
    if _sem_acento(expressao) == _sem_acento("Sorriso alegre"):
        # Boca aberta sorridente com dentinhos e língua.
        _elipse(d, 229, 251, 283, 284, fill=(142, 54, 60), outline=boca, width=3.4)
        _rrect(d, 238, 254, 274, 264, 4.5, fill=(255, 255, 255))
        _elipse(d, 247, 271, 265, 280, fill=(238, 132, 140))
        _arco(d, 230, 250, 282, 280, 202, 338, boca, 2.6)
        # Cantinhos do sorriso levemente levantados.
        _linha(d, [(229, 262), (225, 258)], boca, 2.6)
        _linha(d, [(283, 262), (287, 258)], boca, 2.6)
    else:
        # Sorriso sereno: linha curva delicada.
        _arco(d, 226, 250, 286, 286, 18, 162, boca, 5.0)
        # Cantinhos arredondados.
        ang = math.radians(20)
        for lado in (-1, 1):
            x = 256 + lado * 29.0 * math.cos(ang)
            y = 267.5 + 17.0 * math.sin(ang)
            _circulo(d, x, y, 2.8, fill=boca)
            _arco(d, x - 5, y - 5, x + 6, y + 5, 0, 180, boca, 2.4)
    return _colar(base, camada)


def _desenhar_cabelo_frente(
    base: Image.Image,
    *,
    estilo_cabelo: str,
    estilo: str,
    cabelo: dict[str, tuple[int, int, int]],
) -> Image.Image:
    camada = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(camada)
    cor, escuro, brilho = cabelo["base"], cabelo["escuro"], cabelo["brilho"]

    if estilo_cabelo == "Curto":
        # Volume no topo + franja com mechas laterais.
        _elipse(d, 170, 106, 342, 214, fill=cor)
        _elipse(d, 184, 142, 252, 198, fill=cor)
        _elipse(d, 216, 136, 294, 194, fill=cor)
        _elipse(d, 260, 142, 328, 198, fill=cor)
        _elipse(d, 170, 172, 196, 242, fill=cor)
        _elipse(d, 316, 172, 342, 242, fill=cor)
        # Contornos suaves nas laterais e na franja.
        _arco(d, 170, 106, 342, 214, 186, 354, escuro, 4.5)
        _arco(d, 170, 148, 206, 242, 150, 255, escuro, 3.2)
        _arco(d, 306, 148, 342, 242, 285, 390, escuro, 3.2)
        # Brilhos.
        _arco(d, 200, 122, 312, 190, 208, 332, brilho, 5.0)
        _arco(d, 224, 134, 292, 178, 222, 318, brilho, 3.0)
    elif estilo_cabelo == "Comprido Liso":
        # Topo do cabelo com linha do cabelo alta e repartida ao meio.
        d.pieslice(_b(168, 106, 344, 242), 180, 360, fill=cor)
        _arco(d, 168, 106, 344, 242, 180, 360, escuro, 4.5)
        # Mechas frontais emoldurando o rosto.
        _rrect(d, 166, 138, 216, 274, 25, fill=cor, outline=escuro, width=4)
        _rrect(d, 296, 138, 346, 274, 25, fill=cor, outline=escuro, width=4)
        _linha(d, [(256, 112), (255, 140), (252, 172)], escuro, 2.8)
        _arco(d, 188, 122, 324, 192, 212, 328, brilho, 5.0)
        _arco(d, 176, 170, 200, 248, 250, 400, brilho, 3.4)
        _arco(d, 312, 170, 336, 248, 140, 290, brilho, 3.4)
    elif estilo_cabelo == "Comprido Encaracolado":
        # Topo volumoso com cachos grandes emoldurando o rosto.
        d.pieslice(_b(164, 102, 348, 240), 180, 360, fill=cor)
        _arco(d, 164, 102, 348, 240, 180, 360, escuro, 4.5)
        for cx, cy, raio in (
            (180, 154, 27), (212, 134, 31), (256, 126, 33), (300, 134, 31),
            (332, 154, 27), (170, 192, 21), (342, 192, 21),
        ):
            _circulo(d, cx, cy, raio, fill=cor, outline=escuro, width=3.8)
            _arco(
                d, cx - raio * 0.52, cy - raio * 0.52, cx + raio * 0.52, cy + raio * 0.52,
                205, 305, brilho, 3.6,
            )
    elif estilo_cabelo == "Cacheado Médio":
        # Cachos fofinhos na frente, formando a franja.
        _elipse(d, 170, 106, 342, 226, fill=cor)
        for cx, cy, raio in (
            (196, 166, 26), (226, 152, 28), (256, 148, 29),
            (286, 152, 28), (316, 166, 26), (178, 196, 19), (334, 196, 19),
        ):
            _circulo(d, cx, cy, raio, fill=cor, outline=escuro, width=3.6)
            _arco(
                d, cx - raio * 0.52, cy - raio * 0.52, cx + raio * 0.52, cy + raio * 0.52,
                205, 305, brilho, 3.6,
            )
    elif estilo_cabelo == "Com Tranças":
        # Cabelo puxado com risca ao meio, deixando as tranças à mostra.
        d.pieslice(_b(168, 106, 344, 240), 180, 360, fill=cor)
        _elipse(d, 168, 172, 198, 242, fill=cor)
        _elipse(d, 314, 172, 344, 242, fill=cor)
        _arco(d, 168, 106, 344, 240, 180, 360, escuro, 4.5)
        _arco(d, 168, 172, 198, 242, 110, 250, escuro, 3.2)
        _arco(d, 314, 172, 344, 242, 290, 430, escuro, 3.2)
        _linha(d, [(256, 112), (255, 140), (252, 172)], escuro, 2.8)
        _arco(d, 188, 122, 324, 194, 212, 328, brilho, 5.0)
        _arco(d, 220, 134, 292, 180, 222, 318, brilho, 3.0)
        for cx in (174, 338):
            _circulo(d, cx, 238, 7, fill=_OURO, outline=_OURO_ESCURO, width=2)
            _circulo(d, cx - 1.6, 236, 2.2, fill=_OURO_CLARO)
    else:  # Preso/Coque
        # Cabelo puxado para trás, com linha do cabelo alta e brilho.
        d.pieslice(_b(170, 106, 342, 240), 180, 360, fill=cor)
        _elipse(d, 170, 166, 200, 242, fill=cor)
        _elipse(d, 312, 166, 342, 242, fill=cor)
        _arco(d, 170, 106, 342, 240, 180, 360, escuro, 4.5)
        _arco(d, 194, 118, 318, 190, 208, 334, brilho, 5.0)
        _arco(d, 218, 134, 300, 180, 220, 322, brilho, 3.0)
        _linha(d, [(256, 112), (255, 140), (250, 170)], escuro, 2.4)
        _linha(d, [(256, 112), (257, 140), (262, 170)], escuro, 2.4)
        if estilo == ESTILOS_GENERO[1]:
            # Pequena faixa dourada combinando com o coque.
            _rrect(d, 238, 112, 274, 120, 4, fill=_OURO, outline=_OURO_ESCURO, width=1.6)

    return _colar(base, camada)


def _desenhar_oculos(base: Image.Image) -> Image.Image:
    """Óculos redondos com armação discreta e lentes translúcidas."""
    lentes = Image.new("RGBA", base.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(lentes)
    for cx in (224, 288):
        _circulo(ld, cx, 224, 23, fill=(214, 236, 250, 56))

    camada = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(camada)
    aro = (74, 52, 38, 255)
    for cx in (224, 288):
        _circulo(d, cx, 224, 23, outline=aro, width=4.0)
        # Reflexo suave nas lentes.
        _arco(d, cx - 17, 207, cx + 9, 227, 198, 262, (255, 255, 255, 185), 2.6)
        # Pequenos parafusos dourados nas laterais.
        _circulo(d, cx - 23, 220, 3.2, fill=_OURO, outline=_OURO_ESCURO, width=1.2)
    _linha(d, [(247, 222), (256, 218), (265, 222)], aro, 3.6)
    _linha(d, [(201, 220), (178, 214)], aro, 3.6)
    _linha(d, [(311, 220), (334, 214)], aro, 3.6)
    return _colar(_colar(base, lentes), camada)


# ---------------------------------------------------------------------------
# API pública
# ---------------------------------------------------------------------------

def normalizar_opcoes(
    estilo: Any = None,
    tom_pele: Any = None,
    estilo_cabelo: Any = None,
    cor_cabelo: Any = None,
    vestimenta: Any = None,
    expressao: Any = None,
    cruz: Any = True,
    usa_oculos: Any = False,
) -> dict[str, Any]:
    """Normaliza as opções (aceitando rótulos, aliases sem acento ou None)."""
    padrao = OPCOES_PADRAO
    return {
        "estilo": _normalizar(estilo, ESTILOS_GENERO, padrao["estilo"], "estilo"),
        "tom_pele": _normalizar(tom_pele, TONS_PELE, padrao["tom_pele"], "tom_pele"),
        "estilo_cabelo": _normalizar(
            estilo_cabelo, ESTILOS_CABELO, padrao["estilo_cabelo"], "estilo_cabelo"
        ),
        "cor_cabelo": _normalizar(
            cor_cabelo, CORES_CABELO, padrao["cor_cabelo"], "cor_cabelo"
        ),
        "vestimenta": _normalizar(
            vestimenta, VESTIMENTAS, padrao["vestimenta"], "vestimenta"
        ),
        "expressao": _normalizar(
            expressao, EXPRESSOES, padrao["expressao"], "expressao"
        ),
        "cruz": _normalizar_cruz(cruz),
        "usa_oculos": _normalizar_booleano(usa_oculos),
    }


def gerar_avatar(
    estilo: Any = None,
    tom_pele: Any = None,
    estilo_cabelo: Any = None,
    cor_cabelo: Any = None,
    vestimenta: Any = None,
    expressao: Any = None,
    cruz: Any = True,
    usa_oculos: Any = False,
    tamanho: int = TAMANHO_AVATAR,
) -> Image.Image:
    """Gera o avatar ilustrado do coroinha como imagem PIL RGB.

    Devolve uma imagem quadrada de ``tamanho`` × ``tamanho`` (padrão 512×512),
    com fundo circular suave. As opções inválidas caem nos padrões.
    """
    opcoes = normalizar_opcoes(
        estilo=estilo,
        tom_pele=tom_pele,
        estilo_cabelo=estilo_cabelo,
        cor_cabelo=cor_cabelo,
        vestimenta=vestimenta,
        expressao=expressao,
        cruz=cruz,
        usa_oculos=usa_oculos,
    )
    pele = _PELE[opcoes["tom_pele"]]
    cabelo = _CABELO[opcoes["cor_cabelo"]]
    vest = _VESTIMENTAS[opcoes["vestimenta"]]

    imagem = _fundo()
    imagem = _cabelo_atras(
        imagem,
        estilo_cabelo=opcoes["estilo_cabelo"],
        estilo=opcoes["estilo"],
        cabelo=cabelo,
    )
    imagem = _desenhar_torso(
        imagem,
        vestimenta=vest,
        estilo=opcoes["estilo"],
        cruz=opcoes["cruz"],
    )
    imagem = _cabelo_frente_laterais(
        imagem,
        estilo_cabelo=opcoes["estilo_cabelo"],
        estilo=opcoes["estilo"],
        cabelo=cabelo,
    )
    imagem = _desenhar_cabeca(imagem, pele=pele, estilo=opcoes["estilo"])
    imagem = _desenhar_rosto(
        imagem,
        pele=pele,
        cabelo=cabelo,
        expressao=opcoes["expressao"],
        estilo=opcoes["estilo"],
    )
    imagem = _desenhar_cabelo_frente(
        imagem,
        estilo_cabelo=opcoes["estilo_cabelo"],
        estilo=opcoes["estilo"],
        cabelo=cabelo,
    )
    if opcoes["usa_oculos"]:
        imagem = _desenhar_oculos(imagem)

    final = imagem.convert("RGB").resize(
        (int(tamanho), int(tamanho)), Image.Resampling.LANCZOS
    )
    return final


def _desenhar_cabeca(
    base: Image.Image, *, pele: dict[str, tuple[int, int, int]], estilo: str
) -> Image.Image:
    """Pescoço, orelhas, cabeça e olhos (camada na ordem correta)."""
    camada = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(camada)
    cor, sombra, contorno = pele["base"], pele["sombra"], pele["contorno"]

    _rrect(d, 228, 278, 284, 352, 16, fill=cor, outline=contorno, width=3)
    _elipse(d, 230, 284, 282, 316, fill=sombra)

    _elipse(d, 166, 202, 192, 242, fill=cor, outline=contorno, width=3)
    _elipse(d, 320, 202, 346, 242, fill=cor, outline=contorno, width=3)
    _arco(d, 173, 213, 187, 233, 60, 280, sombra, 3)
    _arco(d, 325, 213, 339, 233, 260, 120, sombra, 3)

    _elipse(d, 178, 122, 334, 304, fill=cor, outline=contorno, width=3.2)

    menina = estilo == ESTILOS_GENERO[1]
    for cx, lado in ((224, -1), (288, 1)):
        _elipse(
            d, cx - 17, 211, cx + 17, 239,
            fill=(255, 255, 255), outline=(72, 46, 38), width=2.4,
        )
        _circulo(d, cx, 225, 9.2, fill=(112, 76, 50))
        _circulo(d, cx, 225, 7.4, fill=(80, 50, 32))
        _circulo(d, cx, 225, 4.7, fill=(26, 18, 14))
        _circulo(d, cx - 3.0, 221.5, 3.0, fill=(255, 255, 255))
        _circulo(d, cx + 3.2, 229.0, 1.5, fill=(255, 255, 255, 200))
        _arco(d, cx - 17, 209, cx + 17, 239, 197, 343, (58, 36, 30), 3.4)
        if menina:
            x_ext = cx + lado * 15.5
            _linha(d, [(x_ext, 215), (x_ext + lado * 7.5, 209.5)], (58, 36, 30), 2.4)
            _linha(d, [(x_ext, 219), (x_ext + lado * 8.5, 215.5)], (58, 36, 30), 2.4)

    return _colar(base, camada)


def gerar_avatar_png(
    estilo: Any = None,
    tom_pele: Any = None,
    estilo_cabelo: Any = None,
    cor_cabelo: Any = None,
    vestimenta: Any = None,
    expressao: Any = None,
    cruz: Any = True,
    usa_oculos: Any = False,
    tamanho: int = TAMANHO_AVATAR,
) -> bytes:
    """Gera o avatar e devolve os bytes de um PNG (512×512 por padrão)."""
    imagem = gerar_avatar(
        estilo=estilo,
        tom_pele=tom_pele,
        estilo_cabelo=estilo_cabelo,
        cor_cabelo=cor_cabelo,
        vestimenta=vestimenta,
        expressao=expressao,
        cruz=cruz,
        usa_oculos=usa_oculos,
        tamanho=tamanho,
    )
    buffer = io.BytesIO()
    imagem.save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()


def salvar_avatar(caminho: Any, **opcoes: Any) -> str:
    """Salva o avatar em PNG no caminho informado e devolve o caminho."""
    from pathlib import Path

    destino = Path(caminho)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(gerar_avatar_png(**opcoes))
    return str(destino)


# ---------------------------------------------------------------------------
# Avatar 3D (Pollinations.ai) — estilo animação Disney/Pixar
# ---------------------------------------------------------------------------

_3D_GENERO: dict[str, str] = {
    "Menino (Coroinha)": "boy",
    "Menina (Cerimoniária/Coroinha)": "girl",
}

_3D_PELE: dict[str, str] = {
    "Claro": "fair light skin",
    "Médio Claro": "warm light olive skin",
    "Pardo": "medium tan brown skin",
    "Moreno": "rich warm brown skin",
    "Negro": "deep dark brown skin",
}

_3D_CABELO: dict[str, str] = {
    "Curto": "short neat hair",
    "Comprido Liso": "long straight hair",
    "Comprido Encaracolado": "long curly voluminous hair",
    "Cacheado Médio": "medium bouncy curly hair",
    "Com Tranças": "braided hair",
    "Preso/Coque": "hair tied in a neat bun",
}

_3D_COR_CABELO: dict[str, str] = {
    "Preto": "black",
    "Castanho Escuro": "dark brown",
    "Castanho Claro": "light brown",
    "Loiro": "blonde",
    "Ruivo": "auburn red",
}

_3D_VESTIMENTA: dict[str, str] = {
    "Batina Vermelha com Sobrepeliz Branca": (
        "wearing a traditional red Catholic altar server cassock with a crisp "
        "white lace surplice"
    ),
    "Batina Preta com Sobrepeliz Branca": (
        "wearing a traditional black Catholic altar server cassock with a crisp "
        "white surplice"
    ),
    "Túnica Branca com Cordão Dourado": (
        "wearing a white altar server alb tied with a golden cincture"
    ),
    "Túnica Branca com Cordão Verde": (
        "wearing a white altar server alb tied with a green cincture"
    ),
    "Túnica Branca com Cordão Roxo": (
        "wearing a white altar server alb tied with a purple cincture"
    ),
}

_3D_EXPRESSAO: dict[str, str] = {
    "Sorriso alegre": "big cheerful warm smile",
    "Sorriso sereno": "gentle peaceful smile",
}


def montar_prompt_avatar_3d(
    genero: Any = None,
    tom_pele: Any = None,
    cor_cabelo: Any = None,
    estilo_cabelo: Any = None,
    vestimenta: Any = None,
    expressao: Any = None,
    com_cruz: Any = True,
    usa_oculos: Any = False,
) -> str:
    """Monta o prompt em inglês do avatar 3D (estilo Disney/Pixar).

    Aceita os mesmos rótulos/aliases do avatar rápido. Óculos e cruz só entram
    no prompt quando marcados.
    """
    opcoes = normalizar_opcoes(
        estilo=genero,
        tom_pele=tom_pele,
        estilo_cabelo=estilo_cabelo,
        cor_cabelo=cor_cabelo,
        vestimenta=vestimenta,
        expressao=expressao,
        cruz=com_cruz,
        usa_oculos=usa_oculos,
    )
    oculos = "wearing cute round glasses" if opcoes["usa_oculos"] else ""
    cruz = (
        "wearing a small wooden and gold cross pendant" if opcoes["cruz"] else ""
    )
    partes = (
        "Cute 3D Disney Pixar style animated character portrait of a friendly "
        f"Catholic altar server {_3D_GENERO[opcoes['estilo']]}",
        _3D_PELE[opcoes["tom_pele"]],
        (
            f"{_3D_CABELO[opcoes['estilo_cabelo']]} in "
            f"{_3D_COR_CABELO[opcoes['cor_cabelo']]} color"
        ),
        oculos,
        _3D_VESTIMENTA[opcoes["vestimenta"]],
        _3D_EXPRESSAO[opcoes["expressao"]],
        cruz,
        "soft warm church sanctuary lighting",
        "3D render",
        "vibrant colors",
        "expressive big eyes",
        "high detail",
        "clean soft pastel background",
        "no text",
        "no watermark",
    )
    return ", ".join(parte for parte in partes if parte)


def gerar_avatar_3d_ia(
    genero: Any,
    tom_pele: Any,
    cor_cabelo: Any,
    estilo_cabelo: Any,
    vestimenta: Any,
    expressao: Any,
    com_cruz: bool = True,
    usa_oculos: bool = False,
) -> Image.Image:
    """Gera um avatar 3D estilo animação via API gratuita do Pollinations.ai.

    Retorna uma imagem ``PIL.Image`` RGB de 512×512 pronta para salvar como PNG.
    Em caso de lentidão/erro de rede levanta :class:`ErroAvatarIA` com uma
    mensagem amigável sugerindo tentar novamente ou usar o modo rápido.
    """
    prompt = montar_prompt_avatar_3d(
        genero=genero,
        tom_pele=tom_pele,
        cor_cabelo=cor_cabelo,
        estilo_cabelo=estilo_cabelo,
        vestimenta=vestimenta,
        expressao=expressao,
        com_cruz=com_cruz,
        usa_oculos=usa_oculos,
    )
    seed = random.randint(1, 2_147_483_647)
    url = (
        f"{POLLINATIONS_URL}{quote(prompt, safe='')}"
        f"?width=512&height=512&nologo=true&seed={seed}"
    )

    try:
        resposta = requests.get(url, timeout=TIMEOUT_AVATAR_3D)
    except requests.Timeout as exc:
        raise ErroAvatarIA(
            "O servidor de avatares 3D demorou mais de 30 segundos para responder. "
            "Tente novamente em instantes ou use o modo rápido "
            f"'{AVATAR_RAPIDO}'."
        ) from exc
    except requests.RequestException as exc:
        raise ErroAvatarIA(
            "Não foi possível conectar ao servidor de avatares 3D. Verifique sua "
            "internet e tente novamente, ou use o modo rápido "
            f"'{AVATAR_RAPIDO}'."
        ) from exc

    status = int(getattr(resposta, "status_code", 200) or 0)
    if status != 200:
        raise ErroAvatarIA(
            f"O servidor de avatares 3D não conseguiu gerar a imagem agora "
            f"(código {status}). Tente novamente em instantes ou use o modo rápido "
            f"'{AVATAR_RAPIDO}'."
        )

    conteudo = resposta.content or b""
    if not conteudo:
        raise ErroAvatarIA(
            "O servidor de avatares 3D retornou uma resposta vazia. Tente novamente "
            f"ou use o modo rápido '{AVATAR_RAPIDO}'."
        )
    try:
        with Image.open(io.BytesIO(conteudo)) as aberta:
            aberta.load()
            imagem = aberta.convert("RGB")
    except Exception as exc:
        raise ErroAvatarIA(
            "O servidor de avatares 3D retornou algo que não é uma imagem válida. "
            f"Tente novamente ou use o modo rápido '{AVATAR_RAPIDO}'."
        ) from exc

    return ImageOps.fit(
        imagem,
        (TAMANHO_AVATAR, TAMANHO_AVATAR),
        method=Image.Resampling.LANCZOS,
        centering=(0.5, 0.35),
    )
