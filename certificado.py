# -*- coding: utf-8 -*-
"""Geração do Certificado de Participação / Dedicação em PDF (ReportLab).

O certificado é uma página A4 em paisagem, com borda litúrgica, foto/avatar
circular do coroinha, nome da capela, nome completo, total de missas servidas,
medalhas conquistadas e linhas para assinatura do Pároco e dos Coordenadores
da Pastoral.
"""

from __future__ import annotations

import io
import re
import unicodedata
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

from PIL import Image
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
PASTA_ICONES_MEDALHAS = BASE_DIR / "icones_medalhas"

# Ícones emoji (Twemoji, CC-BY 4.0) usados ao lado de cada medalha no PDF.
ICONES_MEDALHAS: dict[str, str] = {
    "10 Missas Servidas": "1f3c5.png",   # 🏅
    "25 Missas Servidas": "1f3c6.png",   # 🏆
    "Anjo da Guarda": "1f525.png",       # 🔥
    "100% Assíduo": "2b50.png",          # ⭐
    "Coroinha Aplicado": "1f4da.png",    # 📚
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
    linhas = [str(texto or "")]
    tamanho = tamanho_min
    for tam in range(int(tamanho_max), int(tamanho_min) - 1, -1):
        linhas = _quebrar_linhas(texto, fonte, tam, largura_max)
        if len(linhas) <= max_linhas:
            tamanho = tam
            break
    if len(linhas) > max_linhas:
        linhas = linhas[:max_linhas]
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


def _desenhar_borda(c: pdfcanvas.Canvas, largura: float, altura: float) -> None:
    c.saveState()
    c.setFillColor(CREME)
    c.rect(0, 0, largura, altura, fill=1, stroke=0)

    # Moldura tripla (dourada externa, bordô interna e filete dourado)
    c.setStrokeColor(OURO)
    c.setLineWidth(3.0)
    c.rect(18, 18, largura - 36, altura - 36, fill=0, stroke=1)
    c.setStrokeColor(BORDO)
    c.setLineWidth(0.9)
    c.rect(27, 27, largura - 54, altura - 54, fill=0, stroke=1)
    c.setStrokeColor(OURO)
    c.setLineWidth(0.45)
    c.rect(32, 32, largura - 64, altura - 64, fill=0, stroke=1)

    # Cantoneiras litúrgicas com losangos
    for x in (27, largura - 27):
        for y in (27, altura - 27):
            _losango(c, x, y, 5.0, OURO)
            _losango(c, x, y, 2.1, BORDO)
    for x in (45, largura - 45):
        for y in (45, altura - 45):
            _losango(c, x, y, 2.0, OURO)

    # Faixas decorativas no topo e na base (a do topo fica acima do título
    # "PASTORAL DOS COROINHAS", sem cruzar o texto).
    c.setStrokeColor(OURO)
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
) -> None:
    """Desenha a foto/avatar circular com aro branco e dourado."""
    try:
        imagem = bc._carregar_foto(foto, nome)
        lado_px = 560
        recorte = bc._foto_circular(imagem, lado_px)
        fundo = Image.new("RGB", (lado_px, lado_px), (255, 249, 238))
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
        c.setStrokeColor(HexColor("#FFFFFF"))
        c.setLineWidth(2.2)
        c.circle(cx, cy, raio + 1.7, stroke=1, fill=0)
        c.setStrokeColor(OURO)
        c.setLineWidth(4.4)
        c.circle(cx, cy, raio + 5.0, stroke=1, fill=0)
        c.restoreState()
    except Exception:
        # Em último caso, desenha um medalhão vazio para não quebrar o PDF.
        c.saveState()
        c.setFillColor(OURO_CLARO)
        c.setStrokeColor(OURO)
        c.setLineWidth(4.0)
        c.circle(cx, cy, raio, stroke=1, fill=1)
        c.restoreState()


def _normalizar_nomes_medalhas(medalhas: Any) -> list[str]:
    if medalhas is None:
        return []
    if isinstance(medalhas, (str, dict)):
        medalhas = [medalhas]
    return conquistas.nomes_medalhas(list(medalhas))


def _caminho_icone_medalha(nome: str) -> Path | None:
    arquivo = ICONES_MEDALHAS.get(str(nome or "").strip())
    if not arquivo:
        return None
    caminho = PASTA_ICONES_MEDALHAS / arquivo
    return caminho if caminho.is_file() else None


def _desenhar_medalhas(
    c: pdfcanvas.Canvas,
    medalhas: Any,
    cx: float,
    y_topo: float,
    largura_max: float,
) -> float:
    """Desenha a lista de medalhas centralizada; devolve o y final (base)."""
    nomes = _normalizar_nomes_medalhas(medalhas)
    fonte_reg = _fontes()["regular"]
    fonte_neg = _fontes()["negrito"]

    _desenhar_texto_espacado(
        c,
        "MEDALHAS CONQUISTADAS",
        cx,
        y_topo,
        fonte_neg,
        10.0,
        OURO_ESCURO,
        1.2,
    )

    y = y_topo - 20.0
    if not nomes:
        c.setFont(fonte_reg, 10.2)
        c.setFillColor(CINZA)
        c.drawCentredString(
            cx, y, "Ainda em caminho — continue servindo com fidelidade!"
        )
        return y

    caminhos = {nome: _caminho_icone_medalha(nome) for nome in nomes}
    tamanho = 10.8
    separador = "   "
    largura_sep = pdfmetrics.stringWidth(separador, fonte_reg, tamanho)

    def dimensoes(nome: str, tam: float) -> tuple[float, float, float]:
        """Devolve (largura_icone, espaço, largura_texto) para a medalha."""
        if caminhos.get(nome) is not None:
            lado = tam + 2.6
            espaco = 2.4
            return lado, espaco, pdfmetrics.stringWidth(nome, fonte_reg, tam)
        prefixo = "★ "
        return 0.0, 0.0, pdfmetrics.stringWidth(prefixo + nome, fonte_reg, tam)

    while tamanho > 8.0:
        maior = max(sum(dimensoes(nome, tamanho)) for nome in nomes)
        if maior <= largura_max:
            break
        tamanho -= 0.3

    linhas: list[list[str]] = []
    atual: list[str] = []
    largura_atual = 0.0
    for nome in nomes:
        largura_bloco = sum(dimensoes(nome, tamanho))
        extra = largura_sep if atual else 0.0
        if atual and largura_atual + extra + largura_bloco > largura_max:
            linhas.append(atual)
            atual = [nome]
            largura_atual = largura_bloco
        else:
            atual.append(nome)
            largura_atual += extra + largura_bloco
    if atual:
        linhas.append(atual)

    for nomes_linha in linhas:
        larguras = [sum(dimensoes(nome, tamanho)) for nome in nomes_linha]
        total = sum(larguras) + largura_sep * (len(nomes_linha) - 1)
        x = cx - total / 2.0
        for indice, nome in enumerate(nomes_linha):
            lado, espaco, _ = dimensoes(nome, tamanho)
            caminho = caminhos.get(nome)
            if caminho is not None:
                c.drawImage(
                    ImageReader(str(caminho)),
                    x,
                    y - lado * 0.20,
                    width=lado,
                    height=lado,
                    mask="auto",
                )
                x += lado + espaco
                c.setFont(fonte_reg, tamanho)
                c.setFillColor(BORDO)
                c.drawString(x, y, nome)
                x += pdfmetrics.stringWidth(nome, fonte_reg, tamanho)
            else:
                c.setFont(fonte_reg, tamanho)
                c.setFillColor(OURO)
                c.drawString(x, y, "★")
                x += pdfmetrics.stringWidth("★ ", fonte_reg, tamanho)
                c.setFillColor(BORDO)
                c.drawString(x, y, nome)
                x += pdfmetrics.stringWidth(nome, fonte_reg, tamanho)
            if indice < len(nomes_linha) - 1:
                x += largura_sep
        y -= 16.5
    return y + 16.5


def nome_arquivo_certificado(nome: Any) -> str:
    """Nome de arquivo seguro para o PDF, ex.: ``certificado_ana_clara.pdf``."""
    base = unicodedata.normalize("NFKD", str(nome or "coroinha"))
    base = base.encode("ascii", "ignore").decode("ascii")
    base = re.sub(r"[^a-zA-Z0-9]+", "_", base).strip("_").lower()
    return f"certificado_{base[:48] or 'coroinha'}.pdf"


def gerar_certificado_pdf(
    nome: str,
    total_servidas: Any,
    medalhas: Any = None,
    foto: Any = None,
    capela: str = CAPELA_PADRAO,
    data_emissao: Any = None,
    data_ingresso: Any = None,
) -> bytes:
    """Gera o certificado em PDF (A4 paisagem) e devolve os bytes.

    ``foto`` aceita bytes, caminho de arquivo, imagem PIL ou ``None`` (avatar
    com as iniciais). ``medalhas`` pode ser a lista de dicts devolvida pelo
    ranking ou uma lista de nomes. ``data_ingresso`` (opcional) acrescenta o
    tempo de dedicação à capela no texto do certificado.
    """
    fontes = _fontes()
    f_regular = fontes["regular"]
    f_negrito = fontes["negrito"]
    f_titulo = fontes["titulo"]

    largura, altura = TAMANHO_PAGINA
    centro_x = largura / 2.0

    try:
        total = max(0, int(total_servidas or 0))
    except (TypeError, ValueError):
        total = 0
    nome_limpo = str(nome or "Coroinha").strip() or "Coroinha"
    capela_limpa = str(capela or CAPELA_PADRAO).strip() or CAPELA_PADRAO
    emissao = _parse_data(data_emissao)
    tempo_pastoral = _tempo_pastoral(data_ingresso)

    buffer = io.BytesIO()
    c = pdfcanvas.Canvas(buffer, pagesize=TAMANHO_PAGINA)
    c.setTitle(f"Certificado - {nome_limpo}")
    c.setAuthor("Pastoral dos Coroinhas")
    c.setSubject("Certificado de Participação e Dedicação")

    _desenhar_borda(c, largura, altura)

    # ------------------------------------------------------------------ topo
    _desenhar_texto_espacado(
        c,
        "PASTORAL DOS COROINHAS",
        centro_x,
        544,
        f_negrito,
        10.2,
        OURO_ESCURO,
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
    c.setFillColor(BORDO)
    c.drawCentredString(centro_x, 518, capela_limpa)

    c.setStrokeColor(OURO)
    c.setLineWidth(0.7)
    c.line(centro_x - 165, 505, centro_x - 18, 505)
    c.line(centro_x + 18, 505, centro_x + 165, 505)
    _losango(c, centro_x, 505, 3.6, OURO)

    c.setFont(f_titulo, 30)
    c.setFillColor(BORDO_ESCURO)
    c.drawCentredString(centro_x, 472, "CERTIFICADO")

    _desenhar_texto_espacado(
        c,
        "DE PARTICIPAÇÃO E DEDICAÇÃO",
        centro_x,
        454,
        f_negrito,
        9.6,
        OURO_ESCURO,
        1.6,
    )

    # ------------------------------------------------------ foto e conteúdo
    _desenhar_foto(c, foto, nome_limpo, cx=145, cy=310, raio=60)

    cx_texto = 520.0
    largura_texto = 530.0

    c.setFont(f_regular, 11.5)
    c.setFillColor(CINZA)
    c.drawCentredString(cx_texto, 407, "Certificamos que")

    y_ultimo_nome, _, _ = _desenhar_texto_ajustado(
        c,
        nome_limpo,
        cx_texto,
        374,
        largura_texto,
        f_titulo,
        BORDO,
        tamanho_max=28,
        tamanho_min=14,
        max_linhas=2,
        fator_linha=1.16,
    )

    c.setFont(f_regular, 11.2)
    c.setFillColor(TINTA)
    y_corpo1 = y_ultimo_nome - 24.0
    c.drawCentredString(
        cx_texto, y_corpo1, "serviu com dedicação à Pastoral dos Coroinhas,"
    )
    y_corpo2 = y_corpo1 - 16.0
    if tempo_pastoral:
        c.drawCentredString(
            cx_texto,
            y_corpo2,
            f"servindo fielmente há {tempo_pastoral} nesta comunidade,",
        )
        y_corpo2 -= 16.0
    c.drawCentredString(
        cx_texto,
        y_corpo2,
        "participando das celebrações com fé, alegria e espírito de serviço.",
    )

    # Selo com o total de missas servidas
    texto_total = (
        f"{total} missa servida" if total == 1 else f"{total} missas servidas"
    )
    c.setFont(f_negrito, 13.0)
    largura_texto_total = pdfmetrics.stringWidth(texto_total, f_negrito, 13.0)
    largura_selo = max(210.0, largura_texto_total + 52.0)
    altura_selo = 31.0
    centro_selo_y = y_corpo2 - 30.0
    c.setFillColor(OURO_CLARO)
    c.setStrokeColor(OURO)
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
    c.setFillColor(BORDO)
    c.setFont(f_negrito, 13.0)
    c.drawCentredString(cx_texto, centro_selo_y - 4.6, texto_total)

    # Medalhas conquistadas
    y_medalhas_titulo = centro_selo_y - altura_selo / 2.0 - 25.0
    _desenhar_medalhas(
        c,
        medalhas,
        cx_texto,
        y_medalhas_titulo,
        largura_max=largura_texto,
    )

    # ------------------------------------------------------------ assinaturas
    data_extenso = f"{emissao.day} de {_MESES[emissao.month - 1]} de {emissao.year}"
    c.setFont(f_regular, 8.8)
    c.setFillColor(CINZA)
    c.drawCentredString(
        centro_x, 130, f"{capela_limpa}, {data_extenso}."
    )

    assinaturas = (
        (160.0, "Pároco", f_negrito, 9.6),
        (421.0, "Coordenador(a) da Pastoral", f_regular, 9.2),
        (682.0, "Coordenador(a) da Pastoral", f_regular, 9.2),
    )
    c.setStrokeColor(BORDO)
    c.setLineWidth(0.8)
    for x, rotulo, fonte, tamanho in assinaturas:
        c.line(x - 90, 104, x + 90, 104)
        c.setFont(fonte, tamanho)
        c.setFillColor(BORDO)
        c.drawCentredString(x, 90, rotulo)

    # Pequeno detalhe litúrgico no rodapé central
    _losango(c, centro_x, 58, 3.2, OURO)
    c.setStrokeColor(OURO)
    c.setLineWidth(0.5)
    c.line(centro_x - 70, 58, centro_x - 12, 58)
    c.line(centro_x + 12, 58, centro_x + 70, 58)

    c.showPage()
    c.save()
    return buffer.getvalue()
