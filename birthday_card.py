# -*- coding: utf-8 -*-
"""Cartão de aniversariantes da Pastoral dos Coroinhas (Pillow/PIL).

Gera uma arte festiva 1080×1080 com a foto/avatar circular do coroinha no
centro, o nome, a data de aniversário e a frase de bênção. Oferece 10 modelos
visuais temáticos e também a lista de aniversariantes do mês (ordenada por dia
e com destaque para quem faz aniversário na semana atual).
"""

from __future__ import annotations

import hashlib
import io
import math
import random
import re
import unicodedata
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Iterable, Mapping

from PIL import Image, ImageDraw, ImageFilter, ImageOps

import card_generator as cg

TAMANHO_CARTAO = 1080
DIAMETRO_FOTO = 360
ENQUADRAMENTO_FOTO = (0.5, 0.35)
FRASE_ANIVERSARIO = (
    "Feliz Aniversário! Que São Tarcísio e São Sebastião abençoem sempre a sua "
    "vida e o seu serviço ao altar!"
)
FRASE_NOSSA_SENHORA = (
    "Parabéns! Que Nossa Senhora cubra você com seu manto sagrado e guie cada "
    "passo da sua caminhada de fé."
)
FRASE_ALEGRIA_SERVIR = (
    "Feliz Aniversário! Que Jesus seja sempre o seu melhor amigo e encha seu "
    "coração de alegria ao servir no altar."
)
FRASE_GRATIDAO_DEDICACAO = (
    "Parabéns pelo seu dia! Obrigado pelo exemplo, zelo e dedicação à nossa "
    "Pastoral dos Coroinhas. Deus te abençoe!"
)
FRASE_BENCAO_BIBLICA = (
    "O Senhor te abençoe e te guarde, ilumine os teus caminhos e te conceda "
    "muita saúde, paz e alegria. Feliz Aniversário!"
)
FRASE_LUZ_PERSEVERANCA = (
    "Feliz Aniversário! Que a luz de Cristo brilhe sempre em você, fortalecendo "
    "sua fé, sua família e sua missão na Igreja."
)
FRASE_CURTA_FESTIVA = (
    "Muitas bênçãos, saúde e alegrias hoje e sempre! Toda a Pastoral dos "
    "Coroinhas celebra a sua vida. Parabéns!"
)
FRASE_ANJO_GUARDA = (
    "Que o seu Anjo da Guarda te proteja hoje e em todos os dias da sua vida. "
    "Feliz Aniversário e muitas graças de Deus!"
)
# Compatibilidade com o nome usado anteriormente.
FRASE_CURTA_ALEGRE = FRASE_CURTA_FESTIVA
MENSAGENS_BENCAO: tuple[tuple[str, str], ...] = (
    ("Padroeiros (São Tarcísio e São Sebastião)", FRASE_ANIVERSARIO),
    ("Proteção de Nossa Senhora", FRASE_NOSSA_SENHORA),
    ("Alegria de Servir ao Altar (Infantil / Novatos)", FRASE_ALEGRIA_SERVIR),
    ("Gratidão pela Dedicação (Veteranos / Jovens)", FRASE_GRATIDAO_DEDICACAO),
    ("Bênção Bíblica (Números 6,24)", FRASE_BENCAO_BIBLICA),
    ("Luz e Perseverança", FRASE_LUZ_PERSEVERANCA),
    ("Curta e Festiva (Para Status)", FRASE_CURTA_FESTIVA),
    ("Bênção do Anjo da Guarda", FRASE_ANJO_GUARDA),
)
OPCAO_MENSAGEM_LIVRE = "✍️ Escrever mensagem personalizada"
OPCOES_MENSAGEM: tuple[str, ...] = tuple(
    rotulo for rotulo, _ in MENSAGENS_BENCAO
) + (OPCAO_MENSAGEM_LIVRE,)
MODELOS_CARTAO: tuple[str, ...] = (
    "1. Bordô Festivo & Balões (Padrão)",
    "2. Azul Mariano & Luzes Douradas",
    "3. Rosa Pastel & Flores Delicadas",
    "4. Dourado Real & Marfim (Solene)",
    "5. Verde Esperança & Alegria",
    "6. Céu Azul & Nuvens Acolhedoras",
    "7. Roxo Litúrgico & Estrelas",
    "8. Moderno Branco & Confetes Coloridos (Clean)",
    "9. Noite Estrelada & Ouro (Juvenil/Veteranos)",
    "10. Terra & Ouro (São Sebastião / Padroeiro)",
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


def resolver_modelo(modelo: Any) -> int:
    """Aceita número (1–10), texto com o número ou o nome do modelo."""
    if modelo is None or isinstance(modelo, bool):
        return 1
    if isinstance(modelo, int):
        indice = modelo
    else:
        texto = " ".join(str(modelo or "").split())
        if not texto:
            return 1
        if texto in MODELOS_CARTAO:
            return MODELOS_CARTAO.index(texto) + 1
        encontrado = re.match(r"^(\d+)", texto)
        if encontrado:
            indice = int(encontrado.group(1))
        else:
            alvo = _sem_acento(texto)
            indice = 1
            for posicao, rotulo in enumerate(MODELOS_CARTAO, start=1):
                rotulo_norm = _sem_acento(rotulo)
                nome_sem_numero = _sem_acento(rotulo.split(". ", 1)[-1])
                if (
                    alvo in rotulo_norm
                    or nome_sem_numero in alvo
                    or rotulo_norm in alvo
                ):
                    indice = posicao
                    break
    if 1 <= indice <= len(MODELOS_CARTAO):
        return indice
    return 1


def nome_modelo(modelo: Any) -> str:
    return MODELOS_CARTAO[resolver_modelo(modelo) - 1]


def resolver_mensagem(mensagem: Any) -> str:
    """Devolve o texto da bênção para o cartão (pronto, rótulo ou livre)."""
    texto = " ".join(str(mensagem if mensagem is not None else "").split())
    if not texto:
        return FRASE_ANIVERSARIO
    alvo = _sem_acento(texto)
    for rotulo, frase in MENSAGENS_BENCAO:
        if alvo == _sem_acento(rotulo) or texto == frase:
            return frase
    # Rótulos usados em versões anteriores continuam sendo aceitos.
    aliases = {
        _sem_acento("São Tarcísio e São Sebastião (padrão)"): FRASE_ANIVERSARIO,
        _sem_acento("Nossa Senhora"): FRASE_NOSSA_SENHORA,
        _sem_acento("Curta e alegre"): FRASE_CURTA_FESTIVA,
    }
    if alvo in aliases:
        return aliases[alvo]
    if alvo == _sem_acento(OPCAO_MENSAGEM_LIVRE) or alvo in (
        "texto livre", "escrever texto livre",
        "mensagem personalizada", "escrever mensagem personalizada",
    ):
        return FRASE_ANIVERSARIO
    return texto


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
        centering=ENQUADRAMENTO_FOTO,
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
    cor_sombra: tuple[int, int, int, int] | None = (52, 10, 36, 255),
) -> float:
    aplicar_sombra = cor_sombra is not None
    if aplicar_sombra:
        if len(cor_sombra) == 3:  # type: ignore[arg-type]
            cor_sombra = tuple(cor_sombra) + (255,)  # type: ignore[assignment]
        aplicar_sombra = int(cor_sombra[3]) > 0  # type: ignore[index]
    for indice, linha in enumerate(linhas):
        y = y_topo + indice * altura_linha + altura_linha / 2
        if aplicar_sombra:
            desenho.text(
                (centro_x + 2, y + 4), linha, font=fonte, fill=cor_sombra, anchor="mm"
            )
        desenho.text((centro_x, y), linha, font=fonte, fill=cor, anchor="mm")
    return y_topo + altura_linha * len(linhas)


def _desenhar_texto_centro(
    desenho: ImageDraw.ImageDraw,
    x: float,
    y: float,
    texto: str,
    fonte: Any,
    cor: tuple[int, int, int, int],
    sombra: tuple[int, int, int, int] | None = None,
    deslocamento: tuple[int, int] = (2, 3),
) -> None:
    if sombra is not None and len(sombra) >= 4 and int(sombra[3]) > 0:
        desenho.text(
            (x + deslocamento[0], y + deslocamento[1]),
            texto, font=fonte, fill=sombra, anchor="mm",
        )
    desenho.text((x, y), texto, font=fonte, fill=cor, anchor="mm")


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


# ---------------------------------------------------------------------------
# Elementos decorativos dos modelos temáticos
# ---------------------------------------------------------------------------

def _estrelas_campo(
    camada: Image.Image,
    rng: random.Random,
    quantidade: int,
    cores: tuple[tuple[int, int, int], ...],
    tamanho: int,
    raio_min: float = 2.0,
    raio_max: float = 5.0,
    alpha: int = 190,
    zona_limpa: bool = True,
) -> None:
    desenho = ImageDraw.Draw(camada)
    for _ in range(quantidade):
        x = rng.uniform(0, tamanho)
        y = rng.uniform(0, tamanho)
        for _tentativa in range(35):
            x = rng.uniform(0, tamanho)
            y = rng.uniform(0, tamanho)
            if zona_limpa and 210 < x < 870 and 175 < y < 1040:
                continue
            break
        cor = rng.choice(cores)
        if rng.random() < 0.42:
            cg._estrela(
                desenho, x, y, rng.uniform(raio_max * 1.8, raio_max * 4.2),
                cor, int(rng.uniform(alpha * 0.65, alpha)),
            )
        else:
            r = rng.uniform(raio_min, raio_max)
            desenho.ellipse(
                (x - r, y - r, x + r, y + r),
                fill=cor + (int(rng.uniform(alpha * 0.45, alpha)),),
            )


def _confetes_bordas(
    camada: Image.Image,
    rng: random.Random,
    quantidade: int,
    cores: tuple[tuple[int, int, int], ...],
    tamanho: int,
    forma: str = "retangulo",
    alpha: int = 220,
    y_min: float = 0.0,
) -> None:
    """Espalha confetes nas bordas, mantendo o centro (foto/textos) limpo."""
    for _ in range(quantidade):
        x = rng.uniform(0, tamanho)
        y = rng.uniform(0, tamanho)
        for _tentativa in range(35):
            x = rng.uniform(0, tamanho)
            y = rng.uniform(y_min, tamanho)
            if 215 < x < 865 and 150 < y < 1040:
                continue
            break
        cor = rng.choice(cores)
        a = int(rng.uniform(alpha * 0.65, alpha))
        if forma == "circulo":
            r = rng.uniform(4, 9)
            ImageDraw.Draw(camada).ellipse(
                (x - r, y - r, x + r, y + r), fill=cor + (a,)
            )
        elif forma in ("quadrado", "losango"):
            lado = rng.uniform(7, 15)
            tile = Image.new("RGBA", (40, 40), (0, 0, 0, 0))
            d_tile = ImageDraw.Draw(tile)
            d_tile.rounded_rectangle(
                (20 - lado / 2, 20 - lado / 2, 20 + lado / 2, 20 + lado / 2),
                radius=2, fill=cor + (a,),
            )
            tile = tile.rotate(
                rng.uniform(0, 180), resample=Image.Resampling.BICUBIC, expand=True
            )
            cg._colar_rgba(camada, tile, int(x - 20), int(y - 20))
        else:
            largura = rng.uniform(10, 22)
            altura = rng.uniform(5, 11)
            tile = Image.new("RGBA", (48, 48), (0, 0, 0, 0))
            d_tile = ImageDraw.Draw(tile)
            d_tile.rounded_rectangle(
                (24 - largura / 2, 24 - altura / 2, 24 + largura / 2, 24 + altura / 2),
                radius=3, fill=cor + (a,),
            )
            tile = tile.rotate(
                rng.uniform(0, 180), resample=Image.Resampling.BICUBIC, expand=True
            )
            cg._colar_rgba(camada, tile, int(x - 24), int(y - 24))


def _desenhar_flor(
    camada: Image.Image,
    cx: float,
    cy: float,
    raio: float,
    cor_petala: tuple[int, int, int],
    cor_centro: tuple[int, int, int],
    alpha: int = 205,
    petalas: int = 5,
    rotacao: float = 0.0,
) -> None:
    desenho = ImageDraw.Draw(camada)
    for i in range(petalas):
        angulo = rotacao + i * 2 * math.pi / petalas
        px = cx + math.cos(angulo) * raio * 0.62
        py = cy + math.sin(angulo) * raio * 0.62
        r = raio * 0.56
        desenho.ellipse(
            (px - r, py - r, px + r, py + r),
            fill=cor_petala + (alpha,),
        )
    r = raio * 0.30
    desenho.ellipse(
        (cx - r, cy - r, cx + r, cy + r),
        fill=cor_centro + (240,),
    )


def _desenhar_nuvem(
    camada: Image.Image,
    cx: float,
    cy: float,
    escala: float = 1.0,
    cor: tuple[int, int, int, int] = (255, 255, 255, 225),
) -> None:
    desenho = ImageDraw.Draw(camada)
    partes = (
        (-78, 14, 58, 42),
        (-32, -18, 66, 58),
        (28, -8, 62, 52),
        (78, 16, 48, 36),
        (0, 24, 106, 38),
    )
    for dx, dy, rx, ry in partes:
        desenho.ellipse(
            (
                cx + (dx - rx) * escala,
                cy + (dy - ry) * escala,
                cx + (dx + rx) * escala,
                cy + (dy + ry) * escala,
            ),
            fill=cor,
        )


# ---------------------------------------------------------------------------
# Fundos dos 10 modelos (1080x1080, apenas Pillow)
# ---------------------------------------------------------------------------

def _fundo_azul_mariano(tamanho: int = TAMANHO_CARTAO) -> Image.Image:
    rng = random.Random(202)
    base = cg._gradiente_linear(tamanho, (15, 23, 42), (30, 58, 138), angulo=24)
    base = Image.alpha_composite(
        base,
        cg._luz_radial(
            tamanho, (tamanho * 0.5, tamanho * 0.04), tamanho * 0.9,
            (255, 226, 150), 0.24,
        ),
    )
    base = Image.alpha_composite(
        base,
        cg._luz_radial(
            tamanho, (tamanho * 0.5, tamanho * 0.37), tamanho * 0.5,
            (96, 165, 250), 0.15,
        ),
    )
    base = Image.alpha_composite(
        base,
        cg._luz_radial(
            tamanho, (tamanho * 0.93, tamanho * 0.9), tamanho * 0.56,
            (59, 130, 246), 0.28,
        ),
    )
    base = Image.alpha_composite(
        base,
        cg._adicionar_brilhos(tamanho, rng, 24, (255, 224, 150), 5, 32, 18, 85, 9),
    )
    estrelas = Image.new("RGBA", (tamanho, tamanho), (0, 0, 0, 0))
    _estrelas_campo(
        estrelas, rng, 48, ((255, 235, 180), (255, 250, 225), (212, 175, 55)),
        tamanho, raio_min=2, raio_max=5, alpha=200,
    )
    base = Image.alpha_composite(base, estrelas)
    particulas = Image.new("RGBA", (tamanho, tamanho), (0, 0, 0, 0))
    _confetes_bordas(
        particulas, rng, 40, ((255, 224, 150), (250, 204, 21), (255, 246, 210)),
        tamanho, forma="circulo", alpha=150,
    )
    base = Image.alpha_composite(base, particulas)
    return base


def _fundo_rosa_pastel(tamanho: int = TAMANHO_CARTAO) -> Image.Image:
    rng = random.Random(303)
    base = cg._gradiente_linear(tamanho, (253, 242, 248), (251, 207, 232), angulo=28)
    base = Image.alpha_composite(
        base,
        cg._luz_radial(
            tamanho, (tamanho * 0.5, tamanho * 0.06), tamanho * 0.86,
            (255, 255, 255), 0.80,
        ),
    )
    base = Image.alpha_composite(
        base,
        cg._luz_radial(
            tamanho, (tamanho * 0.9, tamanho * 0.9), tamanho * 0.58,
            (244, 180, 210), 0.32,
        ),
    )
    base = Image.alpha_composite(
        base,
        cg._adicionar_brilhos(tamanho, rng, 18, (255, 255, 255), 10, 44, 30, 85, 12),
    )

    detalhes = Image.new("RGBA", (tamanho, tamanho), (0, 0, 0, 0))
    # Folhinhas delicadas ao redor das flores
    for cx, cy, comp, larg, ang in (
        (74, 150, 88, 34, 32), (1006, 166, 92, 36, 148),
        (60, 430, 78, 30, 55), (1018, 456, 80, 32, 126),
        (124, 918, 88, 34, 35), (958, 944, 86, 34, 146),
    ):
        cg._folha_em(detalhes, cx, cy, comp, larg, ang, (129, 178, 139), 145, 65)

    flores = (
        (112, 132, 46, 0.1, (255, 255, 255)),
        (972, 148, 50, 0.5, (255, 228, 240)),
        (76, 444, 38, 0.3, (249, 168, 212)),
        (1004, 462, 42, 0.7, (255, 255, 255)),
        (130, 912, 44, 0.2, (255, 228, 240)),
        (958, 934, 46, 0.4, (249, 168, 212)),
        (186, 232, 24, 0.6, (252, 231, 243)),
        (906, 244, 26, 0.15, (255, 255, 255)),
    )
    for cx, cy, raio, rot, petala in flores:
        _desenhar_flor(
            detalhes, cx, cy, raio, petala, (212, 175, 55),
            alpha=205, rotacao=rot,
        )
    base = Image.alpha_composite(base, detalhes)

    estrelas = Image.new("RGBA", (tamanho, tamanho), (0, 0, 0, 0))
    _estrelas_campo(
        estrelas, rng, 18, ((255, 255, 255), (249, 168, 212), (255, 240, 246)),
        tamanho, raio_min=2, raio_max=4, alpha=140,
    )
    base = Image.alpha_composite(base, estrelas)
    return base


def _fundo_dourado_marfim(tamanho: int = TAMANHO_CARTAO) -> Image.Image:
    rng = random.Random(404)
    base = cg._gradiente_linear(tamanho, (255, 252, 244), (244, 230, 202), angulo=20)
    base = Image.alpha_composite(
        base,
        cg._luz_radial(
            tamanho, (tamanho * 0.5, tamanho * 0.05), tamanho * 0.88,
            (255, 255, 255), 0.85,
        ),
    )
    base = Image.alpha_composite(
        base,
        cg._luz_radial(
            tamanho, (tamanho * 0.5, 400 / 1080 * tamanho), tamanho * 0.55,
            (255, 238, 190), 0.45,
        ),
    )
    raios = cg._raios(
        tamanho, (tamanho * 0.5, 400 / 1080 * tamanho), 36, 0, 360,
        1200, (232, 196, 120), 24, 2.4,
    )
    base = Image.alpha_composite(base, raios.filter(ImageFilter.GaussianBlur(3.0)))
    base = Image.alpha_composite(
        base,
        cg._luz_radial(
            tamanho, (tamanho * 0.06, tamanho * 0.94), tamanho * 0.56,
            (212, 175, 110), 0.30,
        ),
    )
    base = Image.alpha_composite(
        base,
        cg._adicionar_brilhos(tamanho, rng, 20, (255, 244, 210), 6, 34, 25, 70, 10),
    )
    estrelas = Image.new("RGBA", (tamanho, tamanho), (0, 0, 0, 0))
    _estrelas_campo(
        estrelas, rng, 22, ((212, 175, 55), (232, 196, 120), (255, 246, 215)),
        tamanho, raio_min=2, raio_max=5, alpha=125,
    )
    base = Image.alpha_composite(base, estrelas)
    return base


def _fundo_verde_esperanca(tamanho: int = TAMANHO_CARTAO) -> Image.Image:
    rng = random.Random(505)
    base = cg._gradiente_linear(tamanho, (6, 78, 59), (16, 185, 129), angulo=24)
    base = Image.alpha_composite(
        base,
        cg._luz_radial(
            tamanho, (tamanho * 0.5, tamanho * 0.02), tamanho * 0.86,
            (255, 244, 200), 0.24,
        ),
    )
    base = Image.alpha_composite(
        base,
        cg._luz_radial(
            tamanho, (tamanho * 0.06, tamanho * 0.95), tamanho * 0.64,
            (3, 52, 40), 0.42,
        ),
    )
    base = Image.alpha_composite(
        base,
        cg._adicionar_brilhos(tamanho, rng, 20, (255, 250, 225), 8, 48, 18, 65, 11),
    )

    festa = Image.new("RGBA", (tamanho, tamanho), (0, 0, 0, 0))
    _confetes_bordas(
        festa, rng, 120,
        ((255, 214, 120), (255, 250, 235), (167, 243, 208),
         (253, 224, 71), (240, 253, 248)),
        tamanho, forma="retangulo", alpha=220,
    )
    desenho = ImageDraw.Draw(festa)
    for _ in range(18):
        cg._estrela(
            desenho,
            rng.uniform(0.05, 0.95) * tamanho,
            rng.uniform(0.05, 0.95) * tamanho,
            rng.uniform(8, 17),
            (255, 246, 214),
            int(rng.uniform(70, 130)),
        )
    _desenhar_balao(desenho, 96, 170, 78, 104, (255, 214, 120))
    _desenhar_balao(desenho, 178, 250, 56, 76, (250, 252, 248))
    _desenhar_balao(desenho, 984, 180, 80, 106, (250, 252, 248))
    _desenhar_balao(desenho, 902, 262, 56, 76, (253, 224, 71))
    _desenhar_balao(desenho, 70, 520, 52, 70, (167, 243, 208))
    _desenhar_balao(desenho, 1010, 540, 54, 72, (255, 214, 120))
    base = Image.alpha_composite(base, festa)
    return base


def _fundo_ceu_azul(tamanho: int = TAMANHO_CARTAO) -> Image.Image:
    rng = random.Random(606)
    base = cg._gradiente_linear(tamanho, (2, 132, 199), (125, 211, 252), angulo=0)
    base = Image.alpha_composite(
        base,
        cg._luz_radial(
            tamanho, (tamanho * 0.15, tamanho * 0.08), tamanho * 0.72,
            (255, 255, 255), 0.30,
        ),
    )
    base = Image.alpha_composite(
        base,
        cg._luz_radial(
            tamanho, (tamanho * 0.86, tamanho * 0.13), tamanho * 0.26,
            (253, 224, 71), 0.58,
        ),
    )
    sol = Image.new("RGBA", (tamanho, tamanho), (0, 0, 0, 0))
    d_sol = ImageDraw.Draw(sol)
    sx, sy = tamanho * 0.86, tamanho * 0.13
    for r, cor in ((64, (253, 224, 71, 225)), (48, (254, 240, 138, 235))):
        d_sol.ellipse((sx - r, sy - r, sx + r, sy + r), fill=cor)
    base = Image.alpha_composite(base, sol)

    nuvens = Image.new("RGBA", (tamanho, tamanho), (0, 0, 0, 0))
    for cx, cy, escala, alpha in (
        (72, 100, 0.78, 190), (985, 268, 0.88, 185),
        (56, 992, 0.85, 185), (1024, 988, 0.90, 190),
        (948, 640, 0.55, 145), (126, 654, 0.50, 135),
    ):
        _desenhar_nuvem(nuvens, cx, cy, escala, (255, 255, 255, alpha))
    base = Image.alpha_composite(base, nuvens.filter(ImageFilter.GaussianBlur(0.8)))

    estrelas = Image.new("RGBA", (tamanho, tamanho), (0, 0, 0, 0))
    _estrelas_campo(
        estrelas, rng, 36, ((255, 255, 255), (255, 246, 190), (253, 224, 71)),
        tamanho, raio_min=2, raio_max=5, alpha=165,
    )
    base = Image.alpha_composite(base, estrelas)
    particulas = Image.new("RGBA", (tamanho, tamanho), (0, 0, 0, 0))
    _confetes_bordas(
        particulas, rng, 48, ((255, 255, 255), (253, 224, 71), (255, 248, 205)),
        tamanho, forma="circulo", alpha=195,
    )
    base = Image.alpha_composite(base, particulas)
    return base


def _fundo_roxo_liturgico(tamanho: int = TAMANHO_CARTAO) -> Image.Image:
    rng = random.Random(707)
    base = cg._gradiente_linear(tamanho, (59, 7, 100), (126, 34, 206), angulo=24)
    base = Image.alpha_composite(
        base,
        cg._luz_radial(
            tamanho, (tamanho * 0.5, tamanho * 0.04), tamanho * 0.9,
            (255, 215, 130), 0.27,
        ),
    )
    base = Image.alpha_composite(
        base,
        cg._luz_radial(
            tamanho, (tamanho * 0.5, tamanho * 0.37), tamanho * 0.52,
            (192, 132, 252), 0.17,
        ),
    )
    base = Image.alpha_composite(
        base,
        cg._luz_radial(
            tamanho, (tamanho * 0.92, tamanho * 0.9), tamanho * 0.58,
            (88, 28, 135), 0.35,
        ),
    )
    base = Image.alpha_composite(
        base,
        cg._adicionar_brilhos(tamanho, rng, 24, (255, 220, 140), 5, 32, 18, 82, 9),
    )
    estrelas = Image.new("RGBA", (tamanho, tamanho), (0, 0, 0, 0))
    _estrelas_campo(
        estrelas, rng, 50, ((255, 235, 180), (255, 250, 230), (216, 180, 254)),
        tamanho, raio_min=2, raio_max=5, alpha=195,
    )
    base = Image.alpha_composite(base, estrelas)
    particulas = Image.new("RGBA", (tamanho, tamanho), (0, 0, 0, 0))
    _confetes_bordas(
        particulas, rng, 36, ((250, 204, 21), (233, 213, 255), (255, 246, 210)),
        tamanho, forma="circulo", alpha=175,
    )
    base = Image.alpha_composite(base, particulas)
    return base


def _fundo_branco_clean(tamanho: int = TAMANHO_CARTAO) -> Image.Image:
    rng = random.Random(808)
    base = Image.new("RGBA", (tamanho, tamanho), (255, 255, 255, 255))
    base = Image.alpha_composite(
        base,
        cg._luz_radial(
            tamanho, (tamanho * 0.5, 400 / 1080 * tamanho), tamanho * 0.48,
            (226, 232, 240), 0.60,
        ),
    )
    cores = (
        (225, 29, 72), (245, 158, 11), (16, 185, 129),
        (14, 165, 233), (124, 58, 237), (236, 72, 153),
    )
    faixa = Image.new("RGBA", (tamanho, tamanho), (0, 0, 0, 0))
    d_faixa = ImageDraw.Draw(faixa)
    largura = tamanho / len(cores)
    for indice, cor in enumerate(cores):
        d_faixa.rectangle(
            (int(indice * largura), 0, int((indice + 1) * largura) + 1, 46),
            fill=cor + (255,),
        )
    base = Image.alpha_composite(base, faixa)

    festa = Image.new("RGBA", (tamanho, tamanho), (0, 0, 0, 0))
    _confetes_bordas(
        festa, rng, 130,
        cores + ((251, 191, 36), (52, 211, 153), (96, 165, 250), (244, 114, 182)),
        tamanho, forma="retangulo", alpha=235, y_min=58,
    )
    _confetes_bordas(
        festa, rng, 40, cores, tamanho, forma="circulo", alpha=225, y_min=58,
    )
    base = Image.alpha_composite(base, festa)
    return base


def _fundo_noite_estrelada(tamanho: int = TAMANHO_CARTAO) -> Image.Image:
    rng = random.Random(909)
    base = cg._gradiente_linear(tamanho, (24, 24, 27), (39, 39, 42), angulo=20)
    base = Image.alpha_composite(
        base,
        cg._luz_radial(
            tamanho, (tamanho * 0.5, tamanho * 0.04), tamanho * 0.82,
            (250, 240, 210), 0.14,
        ),
    )
    base = Image.alpha_composite(
        base,
        cg._luz_radial(
            tamanho, (tamanho * 0.9, tamanho * 0.92), tamanho * 0.56,
            (120, 113, 108), 0.22,
        ),
    )
    base = Image.alpha_composite(
        base,
        cg._adicionar_brilhos(tamanho, rng, 20, (212, 175, 55), 5, 30, 15, 70, 10),
    )
    estrelas = Image.new("RGBA", (tamanho, tamanho), (0, 0, 0, 0))
    _estrelas_campo(
        estrelas, rng, 62,
        ((255, 255, 255), (250, 204, 21), (229, 231, 235), (212, 175, 55)),
        tamanho, raio_min=2, raio_max=5, alpha=190,
    )
    base = Image.alpha_composite(base, estrelas)
    metais = Image.new("RGBA", (tamanho, tamanho), (0, 0, 0, 0))
    _confetes_bordas(
        metais, rng, 100,
        ((212, 175, 55), (229, 231, 235), (250, 204, 21),
         (255, 255, 255), (161, 161, 170), (245, 208, 120)),
        tamanho, forma="retangulo", alpha=215,
    )
    _confetes_bordas(
        metais, rng, 36,
        ((212, 175, 55), (229, 231, 235), (250, 204, 21)),
        tamanho, forma="circulo", alpha=200,
    )
    base = Image.alpha_composite(base, metais)
    return base


def _fundo_terra_ouro(tamanho: int = TAMANHO_CARTAO) -> Image.Image:
    rng = random.Random(1010)
    base = cg._gradiente_linear(tamanho, (124, 45, 18), (217, 119, 6), angulo=26)
    base = Image.alpha_composite(
        base,
        cg._luz_radial(
            tamanho, (tamanho * 0.5, tamanho * 0.03), tamanho * 0.88,
            (255, 230, 160), 0.28,
        ),
    )
    base = Image.alpha_composite(
        base,
        cg._luz_radial(
            tamanho, (tamanho * 0.06, tamanho * 0.95), tamanho * 0.62,
            (69, 26, 10), 0.42,
        ),
    )
    raios = cg._raios(
        tamanho, (tamanho * 0.5, 400 / 1080 * tamanho), 28, 0, 360,
        980, (255, 224, 150), 16, 2.6,
    )
    base = Image.alpha_composite(base, raios.filter(ImageFilter.GaussianBlur(3.0)))
    base = Image.alpha_composite(
        base,
        cg._adicionar_brilhos(tamanho, rng, 22, (255, 228, 160), 5, 34, 18, 75, 10),
    )
    estrelas = Image.new("RGBA", (tamanho, tamanho), (0, 0, 0, 0))
    _estrelas_campo(
        estrelas, rng, 30, ((255, 232, 170), (255, 248, 225), (250, 204, 21)),
        tamanho, raio_min=2, raio_max=5, alpha=165,
    )
    base = Image.alpha_composite(base, estrelas)
    detalhes = Image.new("RGBA", (tamanho, tamanho), (0, 0, 0, 0))
    _confetes_bordas(
        detalhes, rng, 80,
        ((255, 224, 150), (255, 246, 220), (250, 204, 21), (254, 240, 138)),
        tamanho, forma="retangulo", alpha=205,
    )
    base = Image.alpha_composite(base, detalhes)
    return base


_FUNDOS_MODELOS = {
    1: _fundo_festivo,
    2: _fundo_azul_mariano,
    3: _fundo_rosa_pastel,
    4: _fundo_dourado_marfim,
    5: _fundo_verde_esperanca,
    6: _fundo_ceu_azul,
    7: _fundo_roxo_liturgico,
    8: _fundo_branco_clean,
    9: _fundo_noite_estrelada,
    10: _fundo_terra_ouro,
}


def _tema_modelo(modelo: int) -> dict[str, Any]:
    temas: dict[int, dict[str, Any]] = {
        1: {
            "kicker": (255, 226, 174, 255),
            "kicker_sombra": (70, 14, 44, 255),
            "titulo": (255, 250, 236, 255),
            "nome": (255, 252, 240, 255),
            "data": (255, 224, 152, 255),
            "frase": (255, 250, 240, 255),
            "sombra": (52, 10, 36, 255),
            "ornamento": (255, 220, 150),
            "moldura": ((24, (255, 214, 128)), (11, (255, 250, 238))),
            "brilho_moldura": None,
            "sombra_foto": (36, 8, 28, 150),
            "blur_sombra": 10,
        },
        2: {
            "kicker": (255, 232, 160, 255),
            "kicker_sombra": (5, 12, 34, 255),
            "titulo": (255, 252, 240, 255),
            "nome": (255, 255, 255, 255),
            "data": (255, 214, 120, 255),
            "frase": (238, 244, 255, 255),
            "sombra": (5, 12, 34, 255),
            "ornamento": (250, 204, 21),
            "moldura": (
                (26, (212, 175, 55)), (19, (15, 23, 42)), (12, (250, 204, 21)),
            ),
            "brilho_moldura": None,
            "sombra_foto": (2, 8, 30, 170),
            "blur_sombra": 12,
        },
        3: {
            "kicker": (140, 40, 80, 255),
            "kicker_sombra": None,
            "titulo": (112, 20, 40, 255),
            "nome": (112, 20, 40, 255),
            "data": (146, 90, 32, 255),
            "frase": (96, 30, 55, 255),
            "sombra": None,
            "ornamento": (212, 175, 55),
            "moldura": ((24, (212, 175, 55)), (14, (255, 250, 252))),
            "brilho_moldura": None,
            "sombra_foto": (180, 110, 140, 95),
            "blur_sombra": 12,
        },
        4: {
            "kicker": (150, 110, 30, 255),
            "kicker_sombra": None,
            "titulo": (110, 20, 35, 255),
            "nome": (110, 20, 35, 255),
            "data": (146, 102, 24, 255),
            "frase": (92, 28, 40, 255),
            "sombra": None,
            "ornamento": (184, 134, 50),
            "moldura": (
                (28, (184, 134, 50)), (21, (255, 251, 242)), (15, (212, 175, 55)),
            ),
            "brilho_moldura": ((232, 190, 110), 90, 16, 14),
            "sombra_foto": (120, 90, 40, 95),
            "blur_sombra": 12,
        },
        5: {
            "kicker": (255, 238, 180, 255),
            "kicker_sombra": (4, 50, 36, 255),
            "titulo": (255, 252, 240, 255),
            "nome": (255, 255, 255, 255),
            "data": (255, 224, 140, 255),
            "frase": (240, 253, 248, 255),
            "sombra": (4, 50, 36, 255),
            "ornamento": (255, 224, 130),
            "moldura": ((24, (255, 214, 128)), (12, (255, 252, 240))),
            "brilho_moldura": None,
            "sombra_foto": (2, 45, 32, 170),
            "blur_sombra": 12,
        },
        6: {
            "kicker": (255, 255, 255, 255),
            "kicker_sombra": (8, 64, 110, 255),
            "titulo": (255, 255, 255, 255),
            "nome": (255, 255, 255, 255),
            "data": (255, 235, 150, 255),
            "frase": (255, 255, 255, 255),
            "sombra": (8, 64, 110, 255),
            "ornamento": (253, 224, 71),
            "moldura": ((24, (255, 255, 255)), (13, (253, 224, 71))),
            "brilho_moldura": None,
            "sombra_foto": (5, 70, 110, 135),
            "blur_sombra": 12,
        },
        7: {
            "kicker": (255, 230, 170, 255),
            "kicker_sombra": (30, 4, 58, 255),
            "titulo": (255, 252, 240, 255),
            "nome": (255, 255, 255, 255),
            "data": (255, 220, 140, 255),
            "frase": (245, 238, 255, 255),
            "sombra": (30, 4, 58, 255),
            "ornamento": (250, 204, 21),
            "moldura": (
                (25, (250, 204, 21)), (17, (88, 28, 135)), (10, (253, 230, 138)),
            ),
            "brilho_moldura": ((250, 204, 21), 135, 16, 16),
            "sombra_foto": (25, 2, 50, 170),
            "blur_sombra": 12,
        },
        8: {
            "kicker": (71, 85, 105, 255),
            "kicker_sombra": None,
            "titulo": (17, 24, 39, 255),
            "nome": (17, 24, 39, 255),
            "data": (190, 24, 93, 255),
            "frase": (55, 65, 81, 255),
            "sombra": None,
            "ornamento": (219, 39, 119),
            "moldura": ((18, (255, 255, 255)), (8, (226, 232, 240))),
            "brilho_moldura": None,
            "sombra_foto": (30, 41, 59, 95),
            "blur_sombra": 20,
        },
        9: {
            "kicker": (229, 231, 235, 255),
            "kicker_sombra": (0, 0, 0, 255),
            "titulo": (255, 255, 255, 255),
            "nome": (255, 255, 255, 255),
            "data": (250, 204, 21, 255),
            "frase": (228, 228, 231, 255),
            "sombra": (0, 0, 0, 255),
            "ornamento": (212, 175, 55),
            "moldura": (
                (26, (212, 175, 55)), (19, (24, 24, 27)), (12, (229, 231, 235)),
            ),
            "brilho_moldura": None,
            "sombra_foto": (0, 0, 0, 185),
            "blur_sombra": 12,
        },
        10: {
            "kicker": (255, 235, 190, 255),
            "kicker_sombra": (74, 26, 10, 255),
            "titulo": (255, 250, 235, 255),
            "nome": (255, 255, 255, 255),
            "data": (255, 226, 150, 255),
            "frase": (255, 244, 224, 255),
            "sombra": (74, 26, 10, 255),
            "ornamento": (255, 220, 140),
            "moldura": (
                (26, (255, 214, 128)), (17, (255, 248, 230)), (11, (212, 175, 55)),
            ),
            "brilho_moldura": ((255, 214, 128), 80, 15, 12),
            "sombra_foto": (60, 20, 8, 170),
            "blur_sombra": 12,
        },
    }
    return temas.get(modelo, temas[1])


def _desenhar_moldura_foto(
    base: Image.Image,
    centro_x: float,
    centro_foto_y: float,
    raio_foto: int,
    tema: dict[str, Any],
) -> Image.Image:
    brilho = tema.get("brilho_moldura")
    if brilho:
        cor_brilho, alpha_brilho, blur_brilho, extra_brilho = brilho
        maior_offset = max(offset for offset, _ in tema["moldura"])
        rb = raio_foto + maior_offset + extra_brilho
        camada_brilho = Image.new("RGBA", base.size, (0, 0, 0, 0))
        d_brilho = ImageDraw.Draw(camada_brilho)
        d_brilho.ellipse(
            (
                centro_x - rb, centro_foto_y - rb,
                centro_x + rb, centro_foto_y + rb,
            ),
            fill=tuple(cor_brilho) + (int(alpha_brilho),),
        )
        base = Image.alpha_composite(
            base, camada_brilho.filter(ImageFilter.GaussianBlur(float(blur_brilho)))
        )

    camada_moldura = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d_moldura = ImageDraw.Draw(camada_moldura)
    for offset, cor in tema["moldura"]:
        r = raio_foto + offset
        d_moldura.ellipse(
            (
                centro_x - r, centro_foto_y - r,
                centro_x + r, centro_foto_y + r,
            ),
            fill=tuple(cor) + (255,),
        )
    return Image.alpha_composite(base, camada_moldura)


def _desenhar_cruz_discreta(
    desenho: ImageDraw.ImageDraw, centro_x: float, y: float = 28.0
) -> None:
    cor = (255, 226, 150, 235)
    desenho.rounded_rectangle(
        (centro_x - 4, y, centro_x + 4, y + 42), radius=2, fill=cor
    )
    desenho.rounded_rectangle(
        (centro_x - 17, y + 13, centro_x + 17, y + 21), radius=2, fill=cor
    )


def gerar_cartao_aniversario(
    nome: str,
    data_aniversario: Any,
    foto: Any = None,
    tamanho: int = TAMANHO_CARTAO,
    modelo: Any = 1,
    mensagem: Any = None,
) -> tuple[Image.Image, bytes]:
    """Gera o cartão festivo de aniversário (1080×1080) e devolve ``(imagem, png)``.

    ``foto`` aceita uma imagem PIL, bytes de imagem, caminho de arquivo ou
    ``None`` (nesse caso cria um avatar com as iniciais do coroinha).
    ``modelo`` aceita 1–10, o nome/numero textual do modelo; ``mensagem`` aceita
    um rótulo pronto de ``MENSAGENS_BENCAO`` ou um texto livre de bênção.
    """
    modelo_num = resolver_modelo(modelo)
    tema = _tema_modelo(modelo_num)
    texto_bencao = resolver_mensagem(mensagem)
    lado = TAMANHO_CARTAO
    base = _FUNDOS_MODELOS[modelo_num](lado)
    desenho = ImageDraw.Draw(base)
    centro_x = lado / 2

    # Cabeçalho e título
    fonte_kicker = cg._carregar_fonte(27, "negrito")
    y_kicker = 82 if modelo_num == 10 else 60
    if modelo_num == 10:
        _desenhar_cruz_discreta(desenho, centro_x, y=24)
    _desenhar_texto_centro(
        desenho, centro_x, y_kicker, "PASTORAL DOS COROINHAS", fonte_kicker,
        tema["kicker"], tema["kicker_sombra"], deslocamento=(2, 3),
    )
    titulo_max = 68 if modelo_num == 10 else 74
    y_titulo = 104 if modelo_num == 10 else 92
    linhas_titulo, fonte_titulo, _ = _ajustar_texto(
        desenho, "Feliz Aniversário!", "titulo", titulo_max, 50, 900,
        max_linhas=1, fator_linha=1.15,
    )
    altura_titulo = int(fonte_titulo.size * 1.15)
    _desenhar_linhas(
        desenho, linhas_titulo, fonte_titulo, centro_x, y_titulo,
        altura_titulo, cor=tema["titulo"], cor_sombra=tema["sombra"],
    )

    # Foto/avatar circular em destaque no centro (360x360, rosto centralizado)
    imagem_foto = _carregar_foto(foto, nome)
    centro_foto_y = 400
    raio_foto = DIAMETRO_FOTO // 2
    sombra = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
    d_sombra = ImageDraw.Draw(sombra)
    desloc_sombra = 8 if modelo_num == 8 else 0
    d_sombra.ellipse(
        (
            centro_x - raio_foto - 28, centro_foto_y - raio_foto - 16,
            centro_x + raio_foto + 28,
            centro_foto_y + raio_foto + 44 + desloc_sombra,
        ),
        fill=tema["sombra_foto"],
    )
    base = Image.alpha_composite(
        base,
        sombra.filter(ImageFilter.GaussianBlur(float(tema["blur_sombra"]))),
    )
    desenho = ImageDraw.Draw(base)

    base = _desenhar_moldura_foto(
        base, centro_x, centro_foto_y, raio_foto, tema
    )
    recorte_foto = _foto_circular(imagem_foto, DIAMETRO_FOTO)
    base.alpha_composite(
        recorte_foto,
        (int(centro_x - raio_foto), int(centro_foto_y - raio_foto)),
    )
    desenho = ImageDraw.Draw(base)

    # Nome (até 2 linhas, com redução automática se necessário)
    linhas_nome, fonte_nome, _ = _ajustar_texto(
        desenho, str(nome or "Coroinha"), "negrito", 58, 30, 910,
        max_linhas=2, fator_linha=1.18,
    )
    altura_linha_nome = int(fonte_nome.size * 1.18)
    y_nome = 618
    fim_nome = _desenhar_linhas(
        desenho, linhas_nome, fonte_nome, centro_x, y_nome,
        altura_linha_nome, cor=tema["nome"], cor_sombra=tema["sombra"],
    )

    # Data de aniversário
    data_txt = formatar_data_aniversario(data_aniversario)
    texto_data = f"Aniversário: {data_txt}"
    linhas_data, fonte_data, _ = _ajustar_texto(
        desenho, texto_data, "negrito", 34, 24, 880,
        max_linhas=1, fator_linha=1.2,
    )
    altura_data = int(fonte_data.size * 1.2)
    y_data = fim_nome + 8
    fim_data = _desenhar_linhas(
        desenho, linhas_data, fonte_data, centro_x, y_data,
        altura_data, cor=tema["data"], cor_sombra=tema["sombra"],
    )

    # Pequeno ornamento entre a data e a frase
    cor_ornamento = tuple(tema["ornamento"])
    y_ornamento = fim_data + 16
    desenho.line(
        (
            centro_x - 120, y_ornamento,
            centro_x - 26, y_ornamento,
        ),
        fill=cor_ornamento + (235,), width=3,
    )
    desenho.line(
        (
            centro_x + 26, y_ornamento,
            centro_x + 120, y_ornamento,
        ),
        fill=cor_ornamento + (235,), width=3,
    )
    cg._estrela(desenho, centro_x, y_ornamento, 12, cor_ornamento, 240)

    # Frase de bênção (ajustada para caber no rodapé)
    y_frase = y_ornamento + 16
    altura_disponivel = max(120, min(210, int(1052 - y_frase)))
    linhas_frase, fonte_frase, _ = _ajustar_texto(
        desenho, texto_bencao, "regular", 38, 20, 830,
        max_linhas=5, altura_max=altura_disponivel, fator_linha=1.34,
    )
    altura_linha_frase = int(fonte_frase.size * 1.34)
    _desenhar_linhas(
        desenho, linhas_frase, fonte_frase, centro_x, y_frase,
        altura_linha_frase, cor=tema["frase"], cor_sombra=tema["sombra"],
    )

    imagem_final = base.convert("RGB")
    if tamanho != lado:
        imagem_final = imagem_final.resize((tamanho, tamanho), Image.Resampling.LANCZOS)
    buffer = io.BytesIO()
    imagem_final.save(buffer, format="PNG", optimize=True)
    return imagem_final, buffer.getvalue()
