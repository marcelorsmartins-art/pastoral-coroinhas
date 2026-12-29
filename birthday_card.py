# -*- coding: utf-8 -*-
"""Cartão de aniversariantes da Pastoral dos Coroinhas (Pillow/PIL).

Gera uma arte festiva 1080×1080 com a foto/avatar circular do coroinha no
centro, o nome, a data de aniversário e a frase de bênção. Também oferece a
lista de aniversariantes do mês (ordenada por dia e com destaque para quem faz
aniversário na semana atual).
"""

from __future__ import annotations

import hashlib
import io
import math
import random
import unicodedata
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Iterable, Mapping

from PIL import Image, ImageDraw, ImageFilter, ImageOps

import card_generator as cg

TAMANHO_CARTAO = 1080
FRASE_ANIVERSARIO = (
    "Feliz Aniversário! Que São Tarcísio e São Sebastião abençoem sempre a sua "
    "vida e o seu serviço ao altar!"
)
MESES = (
    "janeiro", "fevereiro", "março", "abril", "maio", "junho",
    "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
)

_PALETA_AVATAR: tuple[tuple[int, int, int], ...] = (
    (164, 62, 104), (176, 116, 36), (48, 124, 138), (103, 72, 164),
    (176, 76, 60), (56, 118, 86),
)


def _sem_acento(texto: Any) -> str:
    base = unicodedata.normalize("NFKD", str(texto or ""))
    return "".join(c for c in base if not unicodedata.combining(c)).casefold()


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


def formatar_data_aniversario(data_aniversario: Any) -> str:
    """Ex.: ``29 de dezembro``."""
    data = _parse_data(data_aniversario)
    if data is None:
        return "data especial"
    return f"{data.day:02d} de {MESES[data.month - 1]}"


def aniversariantes_do_mes(
    coroinhas: Iterable[Mapping[str, Any]],
    referencia: Any = None,
) -> list[dict[str, Any]]:
    """Lista os coroinhas com aniversário no mês de ``referencia`` (hoje por padrão).

    Ordena pelo dia do aniversário e nome. Cada item contém:
    - ``coroinha``: o dicionário original;
    - ``dia`` e ``mes``: dia e mês do aniversário;
    - ``na_semana``: True se o aniversário cai na semana atual (segunda a domingo);
    - ``data_formatada``: ex.: ``29 de dezembro``.
    """
    hoje = _parse_data(referencia) or date.today()
    inicio_semana = hoje - timedelta(days=hoje.weekday())
    fim_semana = inicio_semana + timedelta(days=6)
    itens: list[dict[str, Any]] = []
    for coroinha in coroinhas:
        nascimento = _parse_data(coroinha.get("data_nascimento"))
        if nascimento is None or nascimento.month != hoje.month:
            continue
        try:
            aniversario_no_ano = date(hoje.year, nascimento.month, nascimento.day)
        except ValueError:
            # 29/02 em ano não bissexto: considera 28/02 para o destaque da semana.
            aniversario_no_ano = date(hoje.year, nascimento.month, 28)
        itens.append(
            {
                "coroinha": coroinha,
                "dia": nascimento.day,
                "mes": nascimento.month,
                "na_semana": inicio_semana <= aniversario_no_ano <= fim_semana,
                "data_formatada": formatar_data_aniversario(nascimento),
            }
        )
    itens.sort(
        key=lambda item: (
            int(item["dia"]),
            str(item["coroinha"].get("nome") or "").casefold(),
            int(item["coroinha"].get("id") or 0),
        )
    )
    return itens


def _iniciais(nome: str) -> str:
    palavras = [p for p in str(nome or "").split() if p]
    if not palavras:
        return "?"
    if len(palavras) == 1:
        return palavras[0][0].upper()
    return (palavras[0][0] + palavras[-1][0]).upper()


def _avatar_iniciais(nome: str, lado: int = 480) -> Image.Image:
    base = _PALETA_AVATAR[
        int(hashlib.md5(str(nome).encode("utf-8")).hexdigest(), 16) % len(_PALETA_AVATAR)
    ]
    fundo = cg._misturar_cor(base, (255, 255, 255), 0.18)
    imagem = Image.new("RGB", (lado, lado), fundo)
    desenho = ImageDraw.Draw(imagem)
    margem = int(lado * 0.07)
    desenho.ellipse(
        (margem, margem, lado - margem, lado - margem), fill=base
    )
    iniciais = _iniciais(nome)
    tamanho_fonte = int(lado * (0.36 if len(iniciais) == 1 else 0.30))
    fonte = cg._carregar_fonte(tamanho_fonte, "negrito")
    desenho.text(
        (lado / 2, lado / 2), iniciais, font=fonte,
        fill=(255, 255, 255), anchor="mm",
    )
    return imagem


def _carregar_foto(foto: Any, nome: str) -> Image.Image:
    """Aceita imagem PIL, bytes, caminho de arquivo ou None (gera avatar)."""
    imagem: Image.Image | None = None
    try:
        if isinstance(foto, Image.Image):
            imagem = foto.copy()
        elif isinstance(foto, (bytes, bytearray)):
            with Image.open(io.BytesIO(bytes(foto))) as aberta:
                aberta.load()
                imagem = aberta.copy()
        elif isinstance(foto, (str, Path)):
            caminho = Path(foto)
            if caminho.is_file():
                with Image.open(caminho) as aberta:
                    aberta.load()
                    imagem = aberta.copy()
    except Exception:
        imagem = None
    if imagem is None:
        return _avatar_iniciais(nome)
    imagem = ImageOps.exif_transpose(imagem)
    if imagem.mode == "P" and "transparency" in imagem.info:
        imagem = imagem.convert("RGBA")
    if imagem.mode in ("RGBA", "LA"):
        rgba = imagem.convert("RGBA")
        fundo = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
        imagem = Image.alpha_composite(fundo, rgba)
    return imagem.convert("RGB")


def _foto_circular(imagem: Image.Image, diametro: int) -> Image.Image:
    recorte = ImageOps.fit(
        imagem.convert("RGB"),
        (diametro, diametro),
        method=Image.Resampling.LANCZOS,
        centering=(0.5, 0.35),
    ).convert("RGBA")
    mascara = Image.new("L", (diametro * 2, diametro * 2), 0)
    ImageDraw.Draw(mascara).ellipse(
        (0, 0, diametro * 2 - 1, diametro * 2 - 1), fill=255
    )
    mascara = mascara.resize((diametro, diametro), Image.Resampling.LANCZOS)
    recorte.putalpha(mascara)
    return recorte


def _quebrar_texto(
    desenho: ImageDraw.ImageDraw, texto: str, fonte: Any, largura_max: float
) -> list[str]:
    palavras = str(texto or "").split()
    if not palavras:
        return [""]
    linhas: list[str] = []
    atual = ""
    for palavra in palavras:
        teste = palavra if not atual else f"{atual} {palavra}"
        if not atual or desenho.textlength(teste, font=fonte) <= largura_max:
            atual = teste
        else:
            linhas.append(atual)
            atual = palavra
    if atual:
        linhas.append(atual)
    return linhas


def _ajustar_texto(
    desenho: ImageDraw.ImageDraw,
    texto: str,
    tipo: str,
    tamanho_inicial: int,
    tamanho_minimo: int,
    largura_max: float,
    max_linhas: int | None = None,
    altura_max: int | None = None,
    fator_linha: float = 1.2,
) -> tuple[list[str], Any, int]:
    linhas: list[str] = []
    fonte = cg._carregar_fonte(tamanho_minimo, tipo)
    tamanho = tamanho_minimo
    for tam in range(tamanho_inicial, tamanho_minimo - 1, -1):
        fonte = cg._carregar_fonte(tam, tipo)
        linhas = _quebrar_texto(desenho, texto, fonte, largura_max)
        altura = int(tam * fator_linha) * len(linhas)
        cabe_linhas = max_linhas is None or len(linhas) <= max_linhas
        cabe_altura = altura_max is None or altura <= altura_max
        if cabe_linhas and cabe_altura:
            tamanho = tam
            return linhas, fonte, tamanho
    return linhas, fonte, tamanho_minimo


def _desenhar_linhas(
    desenho: ImageDraw.ImageDraw,
    linhas: list[str],
    fonte: Any,
    centro_x: float,
    y_topo: float,
    altura_linha: int,
    cor: tuple[int, int, int, int],
    cor_sombra: tuple[int, int, int, int] = (52, 10, 36, 255),
) -> float:
    for indice, linha in enumerate(linhas):
        y = y_topo + indice * altura_linha + altura_linha / 2
        desenho.text(
            (centro_x + 2, y + 4), linha, font=fonte, fill=cor_sombra, anchor="mm"
        )
        desenho.text((centro_x, y), linha, font=fonte, fill=cor, anchor="mm")
    return y_topo + altura_linha * len(linhas)


def _desenhar_balao(
    desenho: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    largura: float,
    altura: float,
    cor: tuple[int, int, int],
) -> None:
    desenho.ellipse(
        (cx - largura / 2, cy - altura / 2, cx + largura / 2, cy + altura / 2),
        fill=cor + (225,),
    )
    desenho.ellipse(
        (
            cx - largura * 0.28, cy - altura * 0.30,
            cx - largura * 0.07, cy - altura * 0.08,
        ),
        fill=(255, 255, 255, 85),
    )
    desenho.polygon(
        [
            (cx - 8, cy + altura / 2 - 3),
            (cx + 8, cy + altura / 2 - 3),
            (cx, cy + altura / 2 + 12),
        ],
        fill=cor + (225,),
    )
    pontos: list[tuple[float, float]] = []
    for passo in range(14):
        t = passo / 13
        pontos.append(
            (
                cx + math.sin(t * math.pi * 1.3) * 18,
                cy + altura / 2 + 12 + t * 132,
            )
        )
    desenho.line(pontos, fill=(255, 240, 220, 135), width=3)


def _fundo_festivo(tamanho: int = TAMANHO_CARTAO) -> Image.Image:
    rng = random.Random(777)
    base = cg._gradiente_linear(tamanho, (102, 26, 72), (220, 92, 76), angulo=24)
    base = Image.alpha_composite(
        base,
        cg._luz_radial(
            tamanho, (tamanho * 0.5, tamanho * 0.02), tamanho * 0.92,
            (255, 228, 172), 0.40,
        ),
    )
    base = Image.alpha_composite(
        base,
        cg._luz_radial(
            tamanho, (tamanho * 0.06, tamanho * 0.95), tamanho * 0.64,
            (70, 16, 56), 0.52,
        ),
    )
    base = Image.alpha_composite(
        base,
        cg._luz_radial(
            tamanho, (tamanho * 0.97, tamanho * 0.88), tamanho * 0.52,
            (255, 158, 118), 0.22,
        ),
    )

    raios = cg._raios(
        tamanho, (tamanho * 0.5, -tamanho * 0.14), 20, 16, 164, 1680,
        (255, 214, 140), 24, 2.0,
    )
    base = Image.alpha_composite(base, raios.filter(ImageFilter.GaussianBlur(2.2)))
    base = Image.alpha_composite(
        base,
        cg._adicionar_brilhos(tamanho, rng, 22, (255, 224, 170), 10, 58, 16, 46, 12),
    )

    festa = Image.new("RGBA", (tamanho, tamanho), (0, 0, 0, 0))
    desenho = ImageDraw.Draw(festa)
    cores_confete = (
        (255, 214, 120), (255, 150, 172), (140, 222, 212),
        (202, 172, 255), (255, 246, 224), (255, 172, 112),
    )
    for _ in range(130):
        x = rng.uniform(0, tamanho)
        y = rng.uniform(0, tamanho)
        # Mantém o centro (foto e textos) mais limpo; confete nas laterais/faixas.
        if 230 < x < 850 and 220 < y < 1030:
            continue
        cor = rng.choice(cores_confete)
        largura = int(rng.uniform(8, 20))
        altura = int(rng.uniform(4, 10))
        tile = Image.new("RGBA", (40, 40), (0, 0, 0, 0))
        d_tile = ImageDraw.Draw(tile)
        d_tile.rounded_rectangle(
            (20 - largura // 2, 20 - altura // 2, 20 + largura // 2, 20 + altura // 2),
            radius=3, fill=cor + (225,),
        )
        tile = tile.rotate(
            rng.uniform(0, 180), resample=Image.Resampling.BICUBIC, expand=True
        )
        cg._colar_rgba(festa, tile, int(x - 20), int(y - 20))

    # Estrelas/faíscas discretas
    for _ in range(16):
        cg._estrela(
            desenho,
            rng.uniform(0.05, 0.95) * tamanho,
            rng.uniform(0.05, 0.95) * tamanho,
            rng.uniform(8, 18),
            (255, 240, 200),
            int(rng.uniform(70, 135)),
        )

    # Balões festivos nos cantos
    _desenhar_balao(desenho, 96, 170, 78, 104, (255, 196, 96))
    _desenhar_balao(desenho, 178, 250, 56, 76, (255, 142, 166))
    _desenhar_balao(desenho, 984, 180, 80, 106, (145, 214, 206))
    _desenhar_balao(desenho, 902, 262, 56, 76, (204, 172, 255))
    _desenhar_balao(desenho, 70, 520, 52, 70, (255, 160, 120))
    _desenhar_balao(desenho, 1010, 540, 54, 72, (255, 210, 122))

    base = Image.alpha_composite(base, festa)
    return base


def gerar_cartao_aniversario(
    nome: str,
    data_aniversario: Any,
    foto: Any = None,
    tamanho: int = TAMANHO_CARTAO,
) -> tuple[Image.Image, bytes]:
    """Gera o cartão festivo de aniversário (1080×1080) e devolve ``(imagem, png)``.

    ``foto`` aceita uma imagem PIL, bytes de imagem, caminho de arquivo ou
    ``None`` (nesse caso cria um avatar com as iniciais do coroinha).
    """
    lado = TAMANHO_CARTAO
    base = _fundo_festivo(lado)
    desenho = ImageDraw.Draw(base)
    centro_x = lado / 2

    # Cabeçalho e título
    fonte_kicker = cg._carregar_fonte(27, "negrito")
    desenho.text(
        (centro_x + 2, 68 + 3), "PASTORAL DOS COROINHAS",
        font=fonte_kicker, fill=(70, 14, 44, 255), anchor="mm",
    )
    desenho.text(
        (centro_x, 68), "PASTORAL DOS COROINHAS",
        font=fonte_kicker, fill=(255, 226, 174, 255), anchor="mm",
    )
    linhas_titulo, fonte_titulo, _ = _ajustar_texto(
        desenho, "Feliz Aniversário!", "titulo", 84, 54, 900,
        max_linhas=1, fator_linha=1.15,
    )
    altura_titulo = int(fonte_titulo.size * 1.15)
    _desenhar_linhas(
        desenho, linhas_titulo, fonte_titulo, centro_x, 112,
        altura_titulo, cor=(255, 250, 236, 255),
    )

    # Foto/avatar circular em destaque no centro
    imagem_foto = _carregar_foto(foto, nome)
    centro_foto_y = 398
    raio_foto = 154
    sombra = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
    d_sombra = ImageDraw.Draw(sombra)
    d_sombra.ellipse(
        (
            centro_x - raio_foto - 28, centro_foto_y - raio_foto - 16,
            centro_x + raio_foto + 28, centro_foto_y + raio_foto + 44,
        ),
        fill=(36, 8, 28, 150),
    )
    base = Image.alpha_composite(base, sombra.filter(ImageFilter.GaussianBlur(10)))
    desenho = ImageDraw.Draw(base)

    camada_moldura = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
    d_moldura = ImageDraw.Draw(camada_moldura)
    d_moldura.ellipse(
        (
            centro_x - raio_foto - 22, centro_foto_y - raio_foto - 22,
            centro_x + raio_foto + 22, centro_foto_y + raio_foto + 22,
        ),
        fill=(255, 214, 128, 255),
    )
    d_moldura.ellipse(
        (
            centro_x - raio_foto - 11, centro_foto_y - raio_foto - 11,
            centro_x + raio_foto + 11, centro_foto_y + raio_foto + 11,
        ),
        fill=(255, 250, 238, 255),
    )
    base = Image.alpha_composite(base, camada_moldura)
    recorte_foto = _foto_circular(imagem_foto, raio_foto * 2)
    base.alpha_composite(
        recorte_foto,
        (int(centro_x - raio_foto), int(centro_foto_y - raio_foto)),
    )
    desenho = ImageDraw.Draw(base)

    # Nome (até 2 linhas, com redução automática se necessário)
    linhas_nome, fonte_nome, _ = _ajustar_texto(
        desenho, str(nome or "Coroinha"), "negrito", 64, 34, 910,
        max_linhas=2, fator_linha=1.18,
    )
    altura_linha_nome = int(fonte_nome.size * 1.18)
    y_nome = 590
    fim_nome = _desenhar_linhas(
        desenho, linhas_nome, fonte_nome, centro_x, y_nome,
        altura_linha_nome, cor=(255, 252, 240, 255),
    )

    # Data de aniversário
    data_txt = formatar_data_aniversario(data_aniversario)
    texto_data = f"Aniversário: {data_txt}"
    linhas_data, fonte_data, _ = _ajustar_texto(
        desenho, texto_data, "negrito", 36, 26, 880,
        max_linhas=1, fator_linha=1.2,
    )
    altura_data = int(fonte_data.size * 1.2)
    y_data = fim_nome + 10
    fim_data = _desenhar_linhas(
        desenho, linhas_data, fonte_data, centro_x, y_data,
        altura_data, cor=(255, 224, 152, 255),
    )

    # Pequeno ornamento entre a data e a frase
    y_ornamento = fim_data + 22
    desenho.line(
        (
            centro_x - 120, y_ornamento,
            centro_x - 26, y_ornamento,
        ),
        fill=(255, 220, 150, 235), width=3,
    )
    desenho.line(
        (
            centro_x + 26, y_ornamento,
            centro_x + 120, y_ornamento,
        ),
        fill=(255, 220, 150, 235), width=3,
    )
    cg._estrela(desenho, centro_x, y_ornamento, 12, (255, 232, 180), 240)

    # Frase de bênção (ajustada para caber no rodapé)
    y_frase = y_ornamento + 20
    linhas_frase, fonte_frase, _ = _ajustar_texto(
        desenho, FRASE_ANIVERSARIO, "regular", 39, 24, 830,
        max_linhas=4, altura_max=205, fator_linha=1.36,
    )
    altura_linha_frase = int(fonte_frase.size * 1.36)
    _desenhar_linhas(
        desenho, linhas_frase, fonte_frase, centro_x, y_frase,
        altura_linha_frase, cor=(255, 250, 240, 255),
    )

    imagem_final = base.convert("RGB")
    if tamanho != lado:
        imagem_final = imagem_final.resize((tamanho, tamanho), Image.Resampling.LANCZOS)
    buffer = io.BytesIO()
    imagem_final.save(buffer, format="PNG", optimize=True)
    return imagem_final, buffer.getvalue()
