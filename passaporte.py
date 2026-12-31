# -*- coding: utf-8 -*-
"""Passaporte Físico das Missas em PDF (ReportLab) — 4 cartões por folha A4.

Cada cartão imprimível traz o nome do coroinha/cerimoniário (ou linha para
preencher, quando o cartão está em branco) e **20 quadrinhos numerados**
(grade 5 colunas × 4 linhas) com o nome abreviado de cada santo, para as
crianças colarem os adesivos das figurinhas na sacristia.

Layout em folha A4 retrato: 2 × 2 cartões (4 por folha), com marcas discretas
de corte. Quando a lista tem apenas um nome, a folha é preenchida com 4 cópias
do mesmo cartão (útil para imprimir e guardar reservas).
"""

from __future__ import annotations

import io
import math
import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Any, Sequence

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas as pdfcanvas

import album_figurinhas as album

BASE_DIR = Path(__file__).resolve().parent
PASTA_FONTES = BASE_DIR / "fonts"

CAPELA_PADRAO = "Capela São Sebastião"
TAMANHO_PAGINA = A4  # 595,28 x 841,89 pt (retrato)
MARGEM_PAGINA = 24.0
ESPACO_CARTOES = 10.0
CARTOES_POR_FOLHA = 4

CREME = HexColor("#FFF9EE")
CREME_CAIXA = HexColor("#FFFDF7")
BORDO = HexColor("#6B1F3A")
BORDO_ESCURO = HexColor("#4A1428")
OURO = HexColor("#C9A227")
OURO_ESCURO = HexColor("#8A6A12")
OURO_CLARO = HexColor("#F3E3B7")
TINTA = HexColor("#3B2A20")
CINZA = HexColor("#7B6C5E")


@lru_cache(maxsize=1)
def _fontes() -> dict[str, str]:
    """Registra as fontes DejaVu do projeto (com fallback para o PDF)."""
    candidatos = {
        "regular": ("PassaporteRegular", "DejaVuSans.ttf", "Helvetica"),
        "negrito": ("PassaporteNegrito", "DejaVuSans-Bold.ttf", "Helvetica-Bold"),
        "titulo": ("PassaporteTitulo", "DejaVuSerif-Bold.ttf", "Times-Bold"),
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


def _sem_acento(texto: Any) -> str:
    bruto = unicodedata.normalize("NFKD", str(texto or ""))
    return "".join(c for c in bruto if not unicodedata.combining(c))


def nome_arquivo_passaporte(nome: str | None = None) -> str:
    """Nome de arquivo amigável para o PDF do passaporte."""
    base = _sem_acento(nome or "coroinhas")
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", base).strip("_").lower()
    return f"passaporte_missoes_{slug or 'coroinhas'}.pdf"


def _largura_texto(texto: str, fonte: str, tamanho: float) -> float:
    return pdfmetrics.stringWidth(str(texto), fonte, tamanho)


def _fonte_ajustada(
    texto: str, tipo: str, tamanho_inicial: float, tamanho_minimo: float, largura_max: float
) -> float:
    fonte = _fontes()[tipo]
    tamanho = float(tamanho_inicial)
    while tamanho > tamanho_minimo and _largura_texto(texto, fonte, tamanho) > largura_max:
        tamanho -= 0.25
    return max(float(tamanho_minimo), tamanho)


def _quebrar_linhas(
    texto: str, fonte: str, tamanho: float, largura_max: float, maximo: int = 2
) -> list[str]:
    palavras = str(texto or "").split()
    if not palavras:
        return []
    linhas: list[str] = []
    atual = palavras[0]
    for palavra in palavras[1:]:
        candidato = f"{atual} {palavra}"
        if _largura_texto(candidato, fonte, tamanho) <= largura_max:
            atual = candidato
        else:
            linhas.append(atual)
            atual = palavra
    linhas.append(atual)
    if len(linhas) > maximo:
        linhas = linhas[:maximo]
        ultima = linhas[-1]
        while ultima and _largura_texto(ultima + "…", fonte, tamanho) > largura_max:
            ultima = ultima[:-1]
        linhas[-1] = ultima + "…"
    return linhas


def _desenhar_cartao(
    c: pdfcanvas.Canvas,
    x: float,
    y: float,
    largura: float,
    altura: float,
    nome: str | None,
    capela: str = CAPELA_PADRAO,
) -> None:
    """Desenha um cartão de passaporte completo (com 20 quadrinhos)."""
    fontes = _fontes()
    freg, fneg, ftit = fontes["regular"], fontes["negrito"], fontes["titulo"]

    # Fundo e moldura dupla.
    c.saveState()
    c.setFillColor(CREME)
    c.roundRect(x, y, largura, altura, 10, stroke=0, fill=1)
    c.setStrokeColor(BORDO)
    c.setLineWidth(1.6)
    c.roundRect(x + 3, y + 3, largura - 6, altura - 6, 8, stroke=1, fill=0)
    c.setStrokeColor(OURO)
    c.setLineWidth(0.8)
    c.roundRect(x + 7, y + 7, largura - 14, altura - 14, 6, stroke=1, fill=0)

    # Cantos ornamentados.
    c.setFillColor(OURO)
    for cx, cy in (
        (x + 13, y + 13), (x + largura - 13, y + 13),
        (x + 13, y + altura - 13), (x + largura - 13, y + altura - 13),
    ):
        r = 2.4
        p = c.beginPath()
        p.moveTo(cx, cy + r)
        p.lineTo(cx + r, cy)
        p.lineTo(cx, cy - r)
        p.lineTo(cx - r, cy)
        p.close()
        c.drawPath(p, stroke=0, fill=1)

    topo = y + altura
    centro_x = x + largura / 2.0
    margem_interna = 12.0
    largura_util = largura - 2 * margem_interna

    # Cabeçalho do cartão.
    c.setFillColor(BORDO_ESCURO)
    c.setFont(fneg, 5.0)
    cabecalho = f"PASTORAL DOS COROINHAS • {(capela or CAPELA_PADRAO).upper()}"
    cabecalho = cabecalho[:92]
    tam_cab = _fonte_ajustada(cabecalho, "negrito", 5.0, 3.6, largura_util)
    c.setFont(fneg, tam_cab)
    c.drawCentredString(centro_x, topo - 19, cabecalho)

    c.setFillColor(BORDO)
    c.setFont(ftit, 12.0)
    c.drawCentredString(centro_x, topo - 34, "PASSAPORTE DAS MISSÕES")

    c.setStrokeColor(OURO)
    c.setLineWidth(0.7)
    c.line(centro_x - 44, topo - 40.5, centro_x - 6, topo - 40.5)
    c.line(centro_x + 6, topo - 40.5, centro_x + 44, topo - 40.5)
    c.setFillColor(OURO)
    r = 1.8
    p = c.beginPath()
    p.moveTo(centro_x, topo - 40.5 + r)
    p.lineTo(centro_x + r, topo - 40.5)
    p.lineTo(centro_x, topo - 40.5 - r)
    p.lineTo(centro_x - r, topo - 40.5)
    p.close()
    c.drawPath(p, stroke=0, fill=1)

    # Nome da criança (ou linha para preencher).
    if nome:
        texto_nome = str(nome).strip()
        tam_nome = _fonte_ajustada(texto_nome, "negrito", 9.2, 5.8, largura_util - 2)
        c.setFillColor(TINTA)
        c.setFont(fneg, tam_nome)
        c.drawCentredString(centro_x, topo - 52.5, texto_nome)
    else:
        c.setFillColor(CINZA)
        c.setFont(freg, 7.2)
        c.drawString(x + margem_interna + 2, topo - 52.5, "Nome:")
        c.setStrokeColor(OURO_ESCURO)
        c.setLineWidth(0.5)
        c.line(x + margem_interna + 26, topo - 54, x + largura - margem_interna - 2, topo - 54)

    c.setFillColor(OURO_ESCURO)
    c.setFont(freg, 5.2)
    c.drawCentredString(
        centro_x, topo - 63, "Cole aqui os adesivos das 20 figurinhas — 5 × 4"
    )

    # Grade 5 colunas × 4 linhas (20 quadrinhos numerados com o santo).
    gap = 4.0
    largura_caixa = (largura_util - gap * (album.COLUNAS_ALBUM - 1)) / album.COLUNAS_ALBUM
    altura_caixa = largura_caixa * 1.4
    gap_y = 5.0
    altura_grade = album.LINHAS_ALBUM * altura_caixa + (album.LINHAS_ALBUM - 1) * gap_y
    topo_grade = topo - 69.0
    area_fundo = y + 19.0
    # Centraliza a grade na área disponível entre o cabeçalho e o rodapé.
    sobra = (topo_grade - area_fundo) - altura_grade
    inicio_topo = topo_grade - max(0.0, sobra / 2.0)

    for indice, figurinha in enumerate(album.FIGURINHAS[: album.TOTAL_FIGURINHAS]):
        linha, coluna = divmod(indice, album.COLUNAS_ALBUM)
        cx = x + margem_interna + coluna * (largura_caixa + gap)
        cy = inicio_topo - (linha + 1) * altura_caixa - linha * gap_y
        c.setFillColor(CREME_CAIXA)
        c.setStrokeColor(OURO_CLARO if linha % 2 else OURO)
        c.setLineWidth(0.55)
        c.roundRect(cx, cy, largura_caixa, altura_caixa, 3.2, stroke=1, fill=1)

        # Cruz/estrela discreta ao fundo.
        c.setStrokeColor(HexColor("#EAD8AE"))
        c.setLineWidth(0.4)
        c.line(cx + largura_caixa * 0.30, cy + altura_caixa * 0.60,
               cx + largura_caixa * 0.70, cy + altura_caixa * 0.60)
        c.line(cx + largura_caixa * 0.50, cy + altura_caixa * 0.45,
               cx + largura_caixa * 0.50, cy + altura_caixa * 0.77)

        # Número da figurinha no canto superior esquerdo.
        raio_num = 5.0
        num_cx = cx + 7.2
        num_cy = cy + altura_caixa - 7.2
        c.setFillColor(OURO)
        c.circle(num_cx, num_cy, raio_num, stroke=0, fill=1)
        c.setFillColor(HexColor("#4A2410"))
        c.setFont(fneg, 5.4)
        c.drawCentredString(num_cx, num_cy - 1.9, str(int(figurinha["numero"])))

        # Nome abreviado do santo no rodapé do quadrinho.
        nome_curto = str(figurinha["nome_curto"])
        largura_nome = largura_caixa - 3.0
        tamanho_nome = 4.6
        while tamanho_nome > 3.1 and _largura_texto(nome_curto, fneg, tamanho_nome) > largura_nome:
            tamanho_nome -= 0.15
        linhas = _quebrar_linhas(nome_curto, fneg, tamanho_nome, largura_nome, maximo=2)
        if len(linhas) > 1:
            tamanho_nome = max(3.1, tamanho_nome - 0.4)
            linhas = _quebrar_linhas(nome_curto, fneg, tamanho_nome, largura_nome, maximo=2)
        c.setFillColor(TINTA)
        c.setFont(fneg, tamanho_nome)
        if len(linhas) == 1:
            c.drawCentredString(cx + largura_caixa / 2.0, cy + 4.0, linhas[0])
        else:
            c.drawCentredString(cx + largura_caixa / 2.0, cy + 7.4, linhas[0])
            c.drawCentredString(cx + largura_caixa / 2.0, cy + 2.8, linhas[1])

    # Rodapé do cartão.
    c.setFillColor(CINZA)
    c.setFont(freg, 4.4)
    c.drawCentredString(
        centro_x, y + 10.0, "Recorte o cartão e cole os adesivos no lugar certo."
    )
    c.restoreState()


def _normalizar_nomes(coroinhas: Any) -> list[str | None]:
    if coroinhas is None:
        return []
    if isinstance(coroinhas, (str, bytes)):
        bruto = [coroinhas]
    elif isinstance(coroinhas, dict):
        bruto = [coroinhas]
    else:
        try:
            bruto = list(coroinhas)
        except TypeError:
            bruto = [coroinhas]
    nomes: list[str | None] = []
    for item in bruto:
        if isinstance(item, dict):
            nome = item.get("nome") or item.get("name") or ""
        else:
            nome = item
        if isinstance(nome, bytes):
            nome = nome.decode("utf-8", "replace")
        nome_limpo = " ".join(str(nome or "").split())
        nomes.append(nome_limpo or None)
    return nomes


def gerar_passaporte_pdf(
    coroinhas: Any,
    capela: str = CAPELA_PADRAO,
    repetir_para_preencher: bool = True,
) -> bytes:
    """Gera o PDF A4 (retrato) do Passaporte das Missões, 4 cartões por folha.

    ``coroinhas`` aceita um nome (str), um dicionário com ``nome`` ou uma lista
    de nomes/dicionários. Cada cartão tem 20 quadrinhos numerados (5 × 4) com o
    nome abreviado de cada santo.

    Com um único nome, a folha traz 4 cópias do cartão desse coroinha. Com
    vários nomes, cada um recebe seu cartão e os espaços restantes da última
    folha ficam em branco (linha para preencher o nome), a menos que
    ``repetir_para_preencher`` seja ``False`` (nesse caso os cartões em branco
    não são adicionados).
    """
    nomes = _normalizar_nomes(coroinhas)
    if not nomes:
        raise ValueError("Informe pelo menos um coroinha para gerar o passaporte.")
    if len(nomes) == 1:
        cartoes: list[str | None] = list(nomes) * 4
    else:
        cartoes = list(nomes)
        if repetir_para_preencher:
            while len(cartoes) % CARTOES_POR_FOLHA:
                cartoes.append(None)
    if not capela:
        capela = CAPELA_PADRAO

    largura_pagina, altura_pagina = TAMANHO_PAGINA
    largura_cartao = (
        largura_pagina - 2 * MARGEM_PAGINA - ESPACO_CARTOES
    ) / 2.0
    altura_cartao = (
        altura_pagina - 2 * MARGEM_PAGINA - ESPACO_CARTOES
    ) / 2.0

    buffer = io.BytesIO()
    c = pdfcanvas.Canvas(buffer, pagesize=TAMANHO_PAGINA)
    c.setTitle("Passaporte das Missões — Pastoral dos Coroinhas")
    c.setAuthor("Pastoral dos Coroinhas")
    c.setSubject("Passaporte físico das missas (20 figurinhas)")

    total_paginas = max(1, math.ceil(len(cartoes) / CARTOES_POR_FOLHA))
    for pagina in range(total_paginas):
        if pagina > 0:
            c.showPage()
        # Marcas discretas de corte entre os 4 cartões.
        c.saveState()
        c.setStrokeColor(OURO_CLARO)
        c.setLineWidth(0.45)
        c.setDash(2, 2)
        c.line(largura_pagina / 2.0, MARGEM_PAGINA, largura_pagina / 2.0, altura_pagina - MARGEM_PAGINA)
        c.line(MARGEM_PAGINA, altura_pagina / 2.0, largura_pagina - MARGEM_PAGINA, altura_pagina / 2.0)
        c.restoreState()
        for slot in range(CARTOES_POR_FOLHA):
            indice = pagina * CARTOES_POR_FOLHA + slot
            if indice >= len(cartoes):
                break
            coluna, linha = divmod(slot, 2)
            x = MARGEM_PAGINA + coluna * (largura_cartao + ESPACO_CARTOES)
            y = (
                MARGEM_PAGINA
                + (1 - linha) * (altura_cartao + ESPACO_CARTOES)
            )
            _desenhar_cartao(
                c, x, y, largura_cartao, altura_cartao,
                cartoes[indice], capela=capela,
            )

    c.save()
    return buffer.getvalue()
