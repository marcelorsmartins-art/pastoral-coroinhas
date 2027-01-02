"""Geração dos cards de escala da Pastoral dos Coroinhas (Pillow/PIL).

Este módulo não depende de Streamlit nem de banco de dados: recebe um
dicionário com os dados da escala (o mesmo formato usado em ``database.py``)
e devolve a imagem pronta para enviar no WhatsApp.

API pública
-----------
- ``gerar_fundos_padrao(pasta_fundos=None, forcar=False)``: garante os fundos
  padrão (1080x1080) em ``fundos/``, incluindo os das 4 cores litúrgicas
  (Verde, Roxo, Branco/Dourado e Vermelho).
- ``gerar_imagem_escala(dados_escala, caminho_fundo=None,
  opacidade_pelicula=0.45, cor_texto="preto", tamanho_fonte=38)``:
  monta o card e retorna ``(imagem_pil, bytes_png)``.
- ``gerar_card_destaques_mes(destaques, mes, ano, fundo=..., capela=...)``:
  gera o pôster 1080x1080 da **Equipe Destaque do Mês** (1 a 6 coroinhas
  em grade dinâmica, fotos circulares com borda dupla dourada, nome curto,
  faixa dourada com a categoria e frase inspiradora no rodapé), com 3
  fundos elegantes: Bordô & Ouro, Azul Mariano & Ouro e Dourado & Marfim.
- ``montar_mensagem_destaques_mes(destaques, mes, ano)``: mensagem pronta
  para copiar e colar no grupo dos pais parabenizando a equipe.

Formato de ``dados_escala``
---------------------------
::

    {
        "data_missa": "2026-01-18" | date(...) | "18/01/2026" | "18/01",
        "dia_semana": "Domingo",            # opcional se a data tiver ano
        "capela": "Capela São José",
        "responsaveis": "Maria e João" | ["Maria", "João"],
        "funcoes": {
            "Cruciferário": "Ana",
            "Ceruferários (Entrada / Evangelho)": ["Ana", "Bia"],
        },
        # ou "funcoes_json": '{"Cruciferário": "Ana", ...}' (string JSON)
        "missa_solene": False,              # True libera as 6 funções extras
    }

As chaves das funções são reconhecidas sem diferenciar maiúsculas/minúsculas
ou acentos (e nomes antigos como "Cruz", "Velas (Entrada / Evangelho)",
"Turíbulo", "Naveta" e "Missal" são exibidos com os nomes atuais), e os nomes
podem vir como texto separado por ``/`` ou como lista. Na Missa Comum são
consideradas as 9 funções litúrgicas fixas; na Missa Solene entram também
Turiferário, Naveteiro, 2º Librífero, Báculo, Mitra e Cerimoniário (15
funções), com ajuste automático de fonte e espaçamento para caber em 1080x1080.
Somente as funções que têm pelo menos um coroinha escalado aparecem no card e
na mensagem do WhatsApp — funções vazias são omitidas.
"""

from __future__ import annotations

import hashlib
import io
import json
import math
import os
import random
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping, Sequence

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

import album_figurinhas as album
import liturgia

BASE_DIR = Path(__file__).resolve().parent
PASTA_FUNDOS = BASE_DIR / "fundos"

TAMANHO_CARD = 1080
MARGEM_X = 72
MARGEM_Y = 56
LARGURA_CONTEUDO = TAMANHO_CARD - 2 * MARGEM_X
ALTURA_DISPONIVEL = TAMANHO_CARD - 2 * MARGEM_Y

FUNCOES_LITURGICAS: tuple[str, ...] = (
    "Procissão",
    "Cruciferário",
    "Microfone",
    "Librífero",
    "Intenções",
    "Ceruferários (Entrada / Evangelho)",
    "Credência",
    "Portador da comunhão",
    "Ofertório",
)

# Funções extras liberadas no modo Missa Solene / Festa do Padroeiro.
FUNCOES_EXTRAS_SOLENE: tuple[str, ...] = (
    "Turiferário",
    "Naveteiro",
    "2º Librífero",
    "Báculo",
    "Mitra",
    "Cerimoniário",
)

FUNCOES_MISSA_SOLENE: tuple[str, ...] = FUNCOES_LITURGICAS + FUNCOES_EXTRAS_SOLENE

DIAS_SEMANA: tuple[str, ...] = (
    "Segunda-feira",
    "Terça-feira",
    "Quarta-feira",
    "Quinta-feira",
    "Sexta-feira",
    "Sábado",
    "Domingo",
)

# Fundos padrão (nome do arquivo, nome de exibição). Os quatro primeiros
# cobrem as 4 cores litúrgicas (Verde, Roxo, Branco/Dourado e Vermelho) e são
# sugeridos automaticamente conforme o Tempo Litúrgico da missa.
FUNDOS_PADRAO: tuple[tuple[str, str], ...] = (
    (liturgia.FUNDO_POR_COR[liturgia.COR_VERDE], "Verde — Tempo Comum"),
    (liturgia.FUNDO_POR_COR[liturgia.COR_ROXO], "Roxo — Quaresma / Advento"),
    (liturgia.FUNDO_POR_COR[liturgia.COR_BRANCO_DOURADO], "Branco/Dourado — Natal / Páscoa"),
    (liturgia.FUNDO_POR_COR[liturgia.COR_VERMELHO], "Vermelho — Ramos / Paixão / Pentecostes"),
    ("liturgico_dourado_suave.png", "Litúrgico Dourado Suave"),
    ("azul_mariano.png", "Azul Mariano"),
)
EXTENSOES_IMAGEM = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}

CORES_TEXTO: dict[str, tuple[int, int, int]] = {
    "preto": (22, 22, 24),
    "black": (22, 22, 24),
    "branco": (255, 255, 255),
    "white": (255, 255, 255),
    "cinza": (95, 95, 100),
    "cinza-escuro": (55, 55, 60),
    "azul": (20, 62, 125),
    "azul-marinho": (16, 40, 86),
    "azul marinho": (16, 40, 86),
    "vinho": (112, 20, 40),
    "vermelho": (155, 30, 34),
    "verde": (24, 88, 62),
    "verde-escuro": (18, 66, 48),
    "marrom": (92, 58, 30),
    "dourado": (138, 100, 24),
    "roxo": (76, 42, 118),
    "laranja": (176, 86, 18),
}

COR_PELICULA_CLARA = (255, 255, 255)   # usada com texto escuro
COR_PELICULA_ESCURA = (16, 18, 24)     # usada com texto claro
COR_DESTAQUE_BASE = (188, 150, 78)     # dourado suave do ornamento divisor

# ---------------------------------------------------------------------------
# Pôster "Equipe Destaque do Mês"
# ---------------------------------------------------------------------------

FUNDOS_DESTAQUE: tuple[str, ...] = (
    "Bordô & Ouro",
    "Azul Mariano & Ouro",
    "Dourado & Marfim",
)
FRASE_DESTAQUE_MES = (
    "Parabéns pelo exemplo, alegria e fidelidade no serviço ao altar!"
)
MESES_DESTAQUE: tuple[str, ...] = (
    "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
    "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro",
)
CATEGORIA_DESTAQUE_PADRAO = "Destaque do Mês"
MIN_DESTAQUES = 1
MAX_DESTAQUES = 6
ENQUADRAMENTO_ROSTO = (0.5, 0.35)
_GRADE_DESTAQUE: dict[int, tuple[int, ...]] = {
    1: (1,),
    2: (2,),
    3: (3,),
    4: (2, 2),
    5: (3, 2),
    6: (3, 3),
}
_DIAMETRO_DESTAQUE: dict[int, int] = {
    1: 400,
    2: 330,
    3: 270,
    4: 244,
    5: 236,
    6: 228,
}
_PALETA_AVATAR_DESTAQUE: tuple[tuple[int, int, int], ...] = (
    (164, 62, 104), (176, 116, 36), (48, 124, 138), (103, 72, 164),
    (176, 76, 60), (56, 118, 86),
)


# ---------------------------------------------------------------------------
# Cores
# ---------------------------------------------------------------------------

def _hex_para_rgb(texto: str) -> tuple[int, int, int]:
    hexa = texto.strip().lstrip("#")
    if len(hexa) == 3:
        hexa = "".join(c * 2 for c in hexa)
    if len(hexa) != 6:
        raise ValueError(f"Cor hexadecimal inválida: {texto!r}. Use o formato #RRGGBB.")
    try:
        return (int(hexa[0:2], 16), int(hexa[2:4], 16), int(hexa[4:6], 16))
    except ValueError as exc:
        raise ValueError(f"Cor hexadecimal inválida: {texto!r}. Use o formato #RRGGBB.") from exc


def _resolver_cor_texto(cor_texto: Any) -> tuple[int, int, int]:
    """ Aceita nome em português/inglês, hexadecimal (#RRGGBB) ou tupla RGB."""
    if isinstance(cor_texto, (tuple, list)) and len(cor_texto) == 3:
        try:
            return tuple(max(0, min(255, int(c))) for c in cor_texto)  # type: ignore[return-value]
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Cor RGB inválida: {cor_texto!r}.") from exc
    if not isinstance(cor_texto, str) or not cor_texto.strip():
        raise ValueError("cor_texto deve ser um nome de cor ou hexadecimal #RRGGBB.")
    texto = cor_texto.strip()
    if texto.startswith("#"):
        return _hex_para_rgb(texto)
    chave = " ".join(texto.lower().split())
    if chave in CORES_TEXTO:
        return CORES_TEXTO[chave]
    raise ValueError(
        f"Cor desconhecida: {cor_texto!r}. Opções: {', '.join(sorted(CORES_TEXTO))} ou #RRGGBB."
    )


def _luminancia(rgb: tuple[int, int, int]) -> float:
    r, g, b = rgb
    return 0.299 * r + 0.587 * g + 0.114 * b


def _misturar_cor(
    cor_a: tuple[int, int, int], cor_b: tuple[int, int, int], peso_a: float
) -> tuple[int, int, int]:
    return tuple(
        round(a * peso_a + b * (1.0 - peso_a)) for a, b in zip(cor_a, cor_b)
    )  # type: ignore[return-value]


def _cor_destaque(cor_texto: tuple[int, int, int]) -> tuple[int, int, int]:
    """Dourado suave inclinado para a cor do texto (fica harmônico em fundo claro/escuro)."""
    return _misturar_cor(COR_DESTAQUE_BASE, cor_texto, 0.72)


# ---------------------------------------------------------------------------
# Fontes (com fallback multiplataforma)
# ---------------------------------------------------------------------------

def _diretorios_fontes() -> tuple[Path, ...]:
    # As fontes empacotadas em fonts/ (DejaVu, com acentos e cedilha) vêm
    # primeiro para o card sair igual no Windows e no Streamlit Cloud (Linux),
    # onde fontes do sistema podem faltar e os acentos viravam quadradinhos.
    candidatos: list[Path] = [BASE_DIR / "fonts"]
    windir = os.environ.get("WINDIR") or os.environ.get("SystemRoot")
    if windir:
        candidatos.append(Path(windir) / "Fonts")
    localappdata = os.environ.get("LOCALAPPDATA")
    if localappdata:
        candidatos.append(Path(localappdata) / "Microsoft" / "Windows" / "Fonts")
    candidatos.extend(
        [
            Path("/usr/share/fonts/truetype/dejavu"),
            Path("/usr/share/fonts/truetype/liberation"),
            Path("/usr/share/fonts/truetype/noto"),
            Path("/System/Library/Fonts"),
            Path("/Library/Fonts"),
        ]
    )
    return tuple(candidatos)


_FONTES_CANDIDATAS: dict[str, tuple[str, ...]] = {
    "titulo": (
        "georgiab.ttf", "Georgia-Bold.ttf", "constanb.ttf", "cambriab.ttf",
        "DejaVuSerif-Bold.ttf", "segoeuib.ttf", "DejaVuSans-Bold.ttf",
    ),
    "negrito": (
        "segoeuib.ttf", "SegoeUI-Bold.ttf", "DejaVuSans-Bold.ttf",
        "LiberationSans-Bold.ttf", "arialbd.ttf",
    ),
    "regular": (
        "segoeui.ttf", "SegoeUI.ttf", "DejaVuSans.ttf",
        "LiberationSans-Regular.ttf", "arial.ttf",
    ),
}


@lru_cache(maxsize=96)
def _carregar_fonte(tamanho: int, tipo: str = "regular") -> ImageFont.FreeTypeFont:
    """Carrega a fonte (com cache). ``tipo``: 'titulo', 'negrito' ou 'regular'."""
    tamanho = max(1, int(tamanho))
    nomes = _FONTES_CANDIDATAS.get(tipo, _FONTES_CANDIDATAS["regular"])
    for diretorio in _diretorios_fontes():
        for nome in nomes:
            caminho = diretorio / nome
            if caminho.is_file():
                try:
                    return ImageFont.truetype(str(caminho), tamanho)
                except OSError:
                    continue
    try:
        return ImageFont.load_default(size=tamanho)
    except TypeError:  # Pillow muito antigo
        return ImageFont.load_default()


# ---------------------------------------------------------------------------
# Normalização dos dados da escala
# ---------------------------------------------------------------------------

def _limpar_espacos(valor: Any) -> str:
    if valor is None:
        return ""
    return " ".join(str(valor).split())


def _normalizar_chave(texto: Any) -> str:
    """Compara nomes de funções ignorando acentos, caixa e espaços extras."""
    sem_acento = "".join(
        c for c in unicodedata.normalize("NFKD", str(texto)) if not unicodedata.combining(c)
    )
    chave = " ".join(sem_acento.lower().split())
    chave = chave.replace(" /", "/").replace("/ ", "/")
    return chave.replace("( ", "(").replace(" )", ")").replace(" (", "(")


# Nomes antigos das funções que continuam aceitos na leitura de escalas já
# gravadas e são exibidos com o nome atual.
_ALIASES_FUNCOES: dict[str, str] = {
    "Servir": "Credência",
    "Cruz": "Cruciferário",
    "Velas": "Ceruferários (Entrada / Evangelho)",
    "Velas (Entrada / Evangelho)": "Ceruferários (Entrada / Evangelho)",
    "Turíbulo": "Turiferário",
    "Naveta": "Naveteiro",
    "Missal": "Librífero",
    "2º Missal": "2º Librífero",
}
_ALIASES_FUNCOES_NORMALIZADOS: dict[str, str] = {
    _normalizar_chave(antigo): atual
    for antigo, atual in _ALIASES_FUNCOES.items()
}


def nome_funcao_exibicao(valor: Any) -> str:
    """Devolve o nome atual da função, aceitando nomes antigos.

    Escalas/participações gravadas antes das trocas podem ter "Servir" no
    lugar de "Credência", "Cruz" no lugar de "Cruciferário", "Velas (Entrada /
    Evangelho)" no lugar de "Ceruferários (Entrada / Evangelho)", "Turíbulo"
    no lugar de "Turiferário", "Naveta" no lugar de "Naveteiro" e "Missal" /
    "2º Missal" no lugar de "Librífero" / "2º Librífero"; a exibição mostra
    sempre o nome atual.
    """
    texto = " ".join(str(valor or "").split())
    if not texto:
        return ""
    return _ALIASES_FUNCOES_NORMALIZADOS.get(_normalizar_chave(texto), texto)


def _interpretar_data(valor: Any) -> tuple[str, str | None]:
    """Retorna ``(dd/mm, dia_da_semana_sugerido)`` a partir de date/str."""
    if valor is None:
        return "", None
    if isinstance(valor, datetime):
        d = valor.date()
        return d.strftime("%d/%m"), DIAS_SEMANA[d.weekday()]
    if isinstance(valor, date):
        return valor.strftime("%d/%m"), DIAS_SEMANA[valor.weekday()]
    texto = str(valor).strip()
    if not texto:
        return "", None
    for fmt, recorte in (
        ("%Y-%m-%d", 10), ("%d/%m/%Y", 10), ("%d-%m-%Y", 10),
        ("%Y/%m/%d", 10), ("%d/%m/%y", 8), ("%d-%m-%y", 8),
    ):
        try:
            d = datetime.strptime(texto[:recorte], fmt).date()
            return d.strftime("%d/%m"), DIAS_SEMANA[d.weekday()]
        except ValueError:
            continue
    for fmt in ("%d/%m", "%d-%m"):
        try:
            return datetime.strptime(texto, fmt).strftime("%d/%m"), None
        except ValueError:
            continue
    return texto, None


_PARTICULAS_NOME = {"de", "da", "do", "das", "dos", "e", "del", "della", "di"}


def _abreviar_nome_base(texto: str) -> str:
    """Primeiro nome + segundo nome + último sobrenome (com partículas)."""
    if not texto:
        return ""
    palavras = texto.split(" ")
    if len(palavras) <= 2:
        return texto
    # Segundo nome: pode vir precedido de partícula ("das Graças", "de Fátima").
    indice = 1
    segundo: list[str] = []
    if palavras[indice].lower() in _PARTICULAS_NOME:
        while (
            indice < len(palavras)
            and palavras[indice].lower() in _PARTICULAS_NOME
        ):
            segundo.append(palavras[indice])
            indice += 1
        if indice >= len(palavras):
            return texto
    segundo.append(palavras[indice])
    indice += 1
    if indice >= len(palavras):
        return texto
    # Último sobrenome: mantém a partícula que o antecede ("da Silva").
    inicio_ultimo = len(palavras) - 1
    while (
        inicio_ultimo > indice
        and palavras[inicio_ultimo - 1].lower() in _PARTICULAS_NOME
    ):
        inicio_ultimo -= 1
    if inicio_ultimo <= indice:
        return texto
    ultimo = palavras[inicio_ultimo:]
    return " ".join([palavras[0], *segundo, *ultimo])


def nome_curto_escala(valor: Any) -> str:
    """Reduz o nome para exibição na escala: primeiro, segundo e último sobrenome.

    Exemplos: ``"Alana Camile Soares"`` → ``"Alana Camile Soares"``;
    ``"Amanda Maria Nuscitelli Gaça"`` → ``"Amanda Maria Gaça"``;
    ``"Gabriele Moreira Santos da Silva"`` → ``"Gabriele Moreira da Silva"``;
    ``"Ana Luiza Leal Kotchi"`` → ``"Ana Luiza Kotchi"``.
    Nomes com até duas palavras são mantidos como estão; quando o segundo
    nome é uma partícula (``"José da Silva"`` ou ``"Maria das Graças"``), ela
    é mantida junto com o nome seguinte. Usado apenas na exibição (card,
    WhatsApp e PDF mensal); o banco continua guardando o nome completo.

    Para diferenciar pessoas que continuam com a mesma abreviação, use
    :func:`nomes_curto_escala` com a lista completa de nomes da escala.
    """
    texto = " ".join(str(valor or "").split())
    return _abreviar_nome_base(texto)


def nomes_curto_escala(valores: Iterable[Any]) -> list[str]:
    """Abrevia uma lista de nomes, mostrando o nome completo em caso de colisão.

    Mantém primeiro nome + segundo nome + último sobrenome quando não há
    conflito; se dois nomes diferentes geram a mesma abreviação, os dois
    aparecem com o nome completo para não serem confundidos.
    """
    textos = [" ".join(str(v or "").split()) for v in valores]
    bases = [_abreviar_nome_base(texto) for texto in textos]
    resultado = list(bases)
    grupos: dict[str, list[int]] = {}
    for indice, base in enumerate(bases):
        if base:
            grupos.setdefault(base.casefold(), []).append(indice)
    for indices in grupos.values():
        nomes_distintos = {textos[i].casefold() for i in indices}
        if len(nomes_distintos) < 2:
            continue
        for i in indices:
            resultado[i] = textos[i]
    return resultado


def _mapa_nomes_curto(valores: Iterable[Any]) -> dict[str, str]:
    """Mapa ``nome completo normalizado (casefold) -> rótulo curto único``."""
    textos = [" ".join(str(v or "").split()) for v in valores]
    rotulos = nomes_curto_escala(textos)
    return {
        texto.casefold(): rotulo
        for texto, rotulo in zip(textos, rotulos)
        if texto
    }


def _normalizar_nomes(valor: Any) -> list[str]:
    """Aceita 'Ana / Bia', ['Ana', 'Bia'] ou None e devolve lista limpa de nomes."""
    if valor is None:
        return []
    if isinstance(valor, str):
        itens: Iterable[Any] = [valor]
    elif isinstance(valor, (list, tuple)):
        itens = valor
    elif isinstance(valor, (set, frozenset)):
        itens = sorted(valor, key=str)
    else:
        itens = [valor]
    nomes: list[str] = []
    for item in itens:
        if item is None:
            continue
        for parte in str(item).split("/"):
            nome = " ".join(parte.split())
            if nome:
                nomes.append(nome)
    return nomes


def _formatar_responsaveis(valor: Any) -> str:
    if valor is None:
        return "—"
    itens: list[str]
    if isinstance(valor, (set, frozenset)):
        itens = [str(v).strip() for v in sorted(valor, key=str) if str(v).strip()]
    elif isinstance(valor, (list, tuple)):
        itens = [str(v).strip() for v in valor if v is not None and str(v).strip()]
    else:
        texto = _limpar_espacos(valor)
        return texto or "—"
    texto = ", ".join(itens)
    return texto or "—"


@dataclass(frozen=True)
class _ConteudoCard:
    cabecalho: str
    responsaveis: str
    funcoes: tuple[tuple[str, tuple[str, ...]], ...]
    observacoes: str = ""


def _preparar_conteudo(
    dados_escala: dict[str, Any],
    funcoes: Sequence[str] | None = None,
    solene: bool | None = None,
) -> _ConteudoCard:
    """Transforma o dicionário da escala no conteúdo textual do card.

    Por padrão usa as 9 funções da Missa Comum. As 6 funções extras da Missa
    Solene (Turiferário, Naveteiro, 2º Librífero, Báculo, Mitra e Cerimoniário) entram
    quando ``solene=True``, quando ``dados_escala["missa_solene"]`` é verdadeiro
    ou quando alguma delas aparece em ``funcoes``/``funcoes_json``. Também é
    possível passar uma sequência explícita em ``funcoes``. Funções sem nenhum
    nome escalado não entram em ``funcoes`` (não aparecem no card nem no
    WhatsApp).
    """
    data_fmt, dia_sugerido = _interpretar_data(dados_escala.get("data_missa"))
    dia_semana = _limpar_espacos(dados_escala.get("dia_semana")) or (dia_sugerido or "")
    capela = _limpar_espacos(dados_escala.get("capela"))
    horario = _limpar_espacos(dados_escala.get("horario"))
    observacoes = _limpar_espacos(dados_escala.get("observacoes"))

    if data_fmt and dia_semana:
        inicio = f"{data_fmt} - {dia_semana}"
    else:
        inicio = data_fmt or dia_semana
    if horario:
        inicio = f"{inicio} • {horario}" if inicio else horario
    cabecalho = " ".join(parte for parte in (inicio, capela) if parte)

    responsaveis = _formatar_responsaveis(dados_escala.get("responsaveis"))

    funcoes_brutas = dados_escala.get("funcoes")
    if funcoes_brutas is None:
        funcoes_brutas = dados_escala.get("funcoes_json")
    if isinstance(funcoes_brutas, str):
        try:
            funcoes_brutas = json.loads(funcoes_brutas) if funcoes_brutas.strip() else {}
        except json.JSONDecodeError:
            funcoes_brutas = {}
    if not isinstance(funcoes_brutas, dict):
        funcoes_brutas = {}

    nomes_brutos: list[str] = []
    funcoes_listadas: list[tuple[str, list[str]]] = []
    for chave, valor in funcoes_brutas.items():
        if chave is None:
            continue
        chave_norm = _normalizar_chave(nome_funcao_exibicao(chave))
        nomes_funcao = [" ".join(str(n or "").split()) for n in _normalizar_nomes(valor)]
        nomes_brutos.extend(nomes_funcao)
        funcoes_listadas.append((chave_norm, nomes_funcao))
    rotulos = _mapa_nomes_curto(nomes_brutos)
    mapa: dict[str, list[str]] = {}
    for chave_norm, nomes_funcao in funcoes_listadas:
        mapa.setdefault(chave_norm, []).extend(
            rotulos.get(nome.casefold(), nome_curto_escala(nome))
            for nome in nomes_funcao
        )

    if funcoes is not None:
        lista_funcoes: Sequence[str] = tuple(funcoes)
    elif solene is not None:
        lista_funcoes = FUNCOES_MISSA_SOLENE if solene else FUNCOES_LITURGICAS
    else:
        extras_norm = {_normalizar_chave(nome) for nome in FUNCOES_EXTRAS_SOLENE}
        tem_extras = any(
            _normalizar_chave(nome_funcao_exibicao(chave)) in extras_norm
            for chave in funcoes_brutas
        )
        marcado_solene = bool(dados_escala.get("missa_solene")) or (
            str(dados_escala.get("tipo_celebracao") or "").strip().lower() == "solene"
        )
        lista_funcoes = (
            FUNCOES_MISSA_SOLENE if (marcado_solene or tem_extras) else FUNCOES_LITURGICAS
        )

    funcoes_card = tuple(
        (nome, nomes)
        for nome in lista_funcoes
        if (nomes := tuple(mapa.get(_normalizar_chave(nome), [])))
    )
    return _ConteudoCard(
        cabecalho=cabecalho,
        responsaveis=responsaveis,
        funcoes=funcoes_card,
        observacoes=observacoes,
    )


# ---------------------------------------------------------------------------
# Layout e quebra automática de linha
# ---------------------------------------------------------------------------

@dataclass
class _LinhaCard:
    segmentos: tuple[tuple[str, str, int], ...] = ()  # (texto, tipo_fonte, tamanho)
    x: float = 0.0
    avanco: float = 0.0
    alinhamento: str = "esquerda"  # "esquerda" ou "centro"
    divisor: bool = False


def _quebrar_por_palavras(
    texto: str, largura_max: float, medir: Callable[[str], float]
) -> list[str]:
    """Quebra um texto em linhas por palavras, respeitando ``largura_max``."""
    palavras = texto.split()
    if not palavras:
        return []
    linhas: list[str] = []
    atual = palavras[0]
    for palavra in palavras[1:]:
        candidato = f"{atual} {palavra}"
        if medir(candidato) <= largura_max:
            atual = candidato
        else:
            linhas.append(atual)
            atual = palavra
    linhas.append(atual)
    return linhas


def _distribuir_nomes(
    nomes: Sequence[str],
    largura_primeira: float,
    largura_seguinte: float,
    medir: Callable[[str], float],
) -> list[tuple[list[str], bool]]:
    """Distribui nomes em linhas separadas por ' / '.

    Retorna pares ``(nomes_da_linha, tem_separador_final)``. A quebra acontece
    sempre entre nomes (um nome nunca é partido), e o separador `` / `` fica no
    fim da linha quando há continuação.
    """
    linhas: list[tuple[list[str], bool]] = []
    total = len(nomes)
    i = 0
    primeira = True
    while i < total:
        largura_max = largura_primeira if primeira else largura_seguinte
        atual = [nomes[i]]
        i += 1
        while i < total:
            candidato = " / ".join(atual + [nomes[i]])
            if i + 1 < total:  # ainda haverá continuação depois deste nome
                candidato += " /"
            if medir(candidato) <= largura_max:
                atual.append(nomes[i])
                i += 1
            else:
                break
        linhas.append((atual, i < total))
        primeira = False
    return linhas


def _fator_espacamento(conteudo: _ConteudoCard) -> float:
    """Compacta o espaçamento vertical quando há mais de 9 funções (Missa Solene)."""
    total = len(conteudo.funcoes)
    if total <= 9:
        return 1.0
    return max(0.42, 1.0 - 0.065 * (total - 9))


def _montar_layout(
    conteudo: _ConteudoCard,
    tamanho_fonte: float,
    escala: float = 1.0,
    fator_espaco: float | None = None,
) -> tuple[list[_LinhaCard], float, float]:
    """Monta as linhas do card para uma escala de fonte.

    Em escalas com mais de 9 funções (Missa Solene), o espaçamento vertical é
    reduzido automaticamente (e a fonte também, se necessário) para que todas
    as funções caibam no card 1080x1080 sem cortes.

    Retorna ``(linhas, altura_total, maior_largura_de_linha)``.
    """
    fator = _fator_espacamento(conteudo) if fator_espaco is None else max(0.3, float(fator_espaco))
    base = max(6.0, tamanho_fonte * escala)
    tam_corpo = max(6, round(base))
    tam_titulo = max(8, round(base * 1.42))
    tam_sub = max(6, round(base * 0.82))

    linhas: list[_LinhaCard] = []

    def medir(texto: str, tipo: str, tam: int) -> float:
        return _carregar_fonte(tam, tipo).getlength(texto)

    def adicionar(
        segmentos: Iterable[tuple[str, str, int]] = (),
        x: float = float(MARGEM_X),
        avanco: float = 0.0,
        alinhamento: str = "esquerda",
        divisor: bool = False,
    ) -> None:
        linhas.append(
            _LinhaCard(
                segmentos=tuple(segmentos),
                x=float(x),
                avanco=float(avanco),
                alinhamento=alinhamento,
                divisor=divisor,
            )
        )

    # ---- Cabeçalho: "[DD/MM] - [Dia da Semana] [Nome da Capela]" ----
    if conteudo.cabecalho:
        partes = _quebrar_por_palavras(
            conteudo.cabecalho, LARGURA_CONTEUDO, lambda t: medir(t, "titulo", tam_titulo)
        )
        for parte in partes:
            adicionar(
                [(parte, "titulo", tam_titulo)],
                x=0,
                avanco=round(tam_titulo * 1.27),
                alinhamento="centro",
            )
        adicionar(avanco=round(base * 0.16 * fator))

    # ---- "Responsáveis da Equipe: [Nomes]" ----
    rotulo_resp = "Responsáveis da Equipe:"
    nomes_resp = conteudo.responsaveis
    avanco_sub = round(tam_sub * 1.38)
    w_rot = medir(rotulo_resp, "negrito", tam_sub)
    w_nomes_resp = medir(" " + nomes_resp, "regular", tam_sub)
    if w_rot + w_nomes_resp <= LARGURA_CONTEUDO:
        adicionar(
            [(rotulo_resp, "negrito", tam_sub), (" " + nomes_resp, "regular", tam_sub)],
            x=0,
            avanco=avanco_sub,
            alinhamento="centro",
        )
    else:
        adicionar([(rotulo_resp, "negrito", tam_sub)], x=0, avanco=avanco_sub, alinhamento="centro")
        for parte in _quebrar_por_palavras(
            nomes_resp, LARGURA_CONTEUDO, lambda t: medir(t, "regular", tam_sub)
        ):
            adicionar([(parte, "regular", tam_sub)], x=0, avanco=avanco_sub, alinhamento="centro")

    # ---- Divisor ornamentado ----
    adicionar(avanco=round(base * 0.52 * fator))
    adicionar(divisor=True, x=0, avanco=max(10.0, round(base * 0.42 * fator)))
    adicionar(avanco=round(base * 0.52 * fator))

    # ---- Lista das funções litúrgicas (9 na Missa Comum; 15 na Missa Solene) ----
    avanco_corpo = round(tam_corpo * 1.36)
    espaco_entre_itens = round(tam_corpo * 0.40 * fator)
    medir_corpo = lambda t: medir(t, "regular", tam_corpo)  # noqa: E731

    for indice, (funcao, nomes) in enumerate(conteudo.funcoes):
        rotulo = f"{funcao}:"
        if not nomes:
            adicionar(
                [(rotulo, "negrito", tam_corpo), (" —", "regular", tam_corpo)],
                avanco=avanco_corpo,
            )
        else:
            texto_nomes = " / ".join(nomes)
            w_rotulo = medir(rotulo, "negrito", tam_corpo)
            w_espaco = medir(" ", "regular", tam_corpo)
            w_nomes = medir(texto_nomes, "regular", tam_corpo)
            if w_rotulo + w_espaco + w_nomes <= LARGURA_CONTEUDO:
                adicionar(
                    [(rotulo, "negrito", tam_corpo), (" " + texto_nomes, "regular", tam_corpo)],
                    avanco=avanco_corpo,
                )
            else:
                prefixo = w_rotulo + w_espaco
                if prefixo <= LARGURA_CONTEUDO * 0.60:
                    # Nomes começam na mesma linha; continuações recuadas até o 1º nome.
                    blocos = _distribuir_nomes(
                        nomes, LARGURA_CONTEUDO - prefixo, LARGURA_CONTEUDO - prefixo, medir_corpo
                    )
                    for posicao, (nomes_linha, tem_sep) in enumerate(blocos):
                        texto = " / ".join(nomes_linha) + (" /" if tem_sep else "")
                        if posicao == 0:
                            adicionar(
                                [(rotulo, "negrito", tam_corpo), (" " + texto, "regular", tam_corpo)],
                                x=MARGEM_X,
                                avanco=avanco_corpo,
                            )
                        else:
                            adicionar(
                                [(texto, "regular", tam_corpo)],
                                x=MARGEM_X + prefixo,
                                avanco=avanco_corpo,
                            )
                else:
                    # Rótulo longo: fica sozinho e os nomes são distribuídos abaixo.
                    adicionar([(rotulo, "negrito", tam_corpo)], x=MARGEM_X, avanco=avanco_corpo)
                    blocos = _distribuir_nomes(
                        nomes, LARGURA_CONTEUDO, LARGURA_CONTEUDO, medir_corpo
                    )
                    for nomes_linha, tem_sep in blocos:
                        texto = " / ".join(nomes_linha) + (" /" if tem_sep else "")
                        adicionar([(texto, "regular", tam_corpo)], x=MARGEM_X, avanco=avanco_corpo)

        if indice < len(conteudo.funcoes) - 1:
            adicionar(avanco=espaco_entre_itens)

    # ---- Observações (opcional), em letra menor no rodapé do card ----
    if conteudo.observacoes:
        adicionar(avanco=round(base * 0.34 * fator))
        texto_obs = f"Observações: {conteudo.observacoes}"
        for parte in _quebrar_por_palavras(
            texto_obs, LARGURA_CONTEUDO, lambda t: medir(t, "regular", tam_sub)
        ):
            adicionar(
                [(parte, "regular", tam_sub)],
                x=0,
                avanco=round(tam_sub * 1.34),
                alinhamento="centro",
            )

    largura_maxima = 0.0
    for linha in linhas:
        if linha.segmentos:
            largura = sum(medir(txt, tipo, tam) for txt, tipo, tam in linha.segmentos)
            largura_maxima = max(largura_maxima, largura)
    altura_total = sum(linha.avanco for linha in linhas)
    return linhas, altura_total, largura_maxima


def _calcular_layout(
    conteudo: _ConteudoCard, tamanho_fonte: float
) -> tuple[list[_LinhaCard], float]:
    """Calcula o layout; reduz a fonte e o espaçamento automaticamente até tudo caber.

    Funciona tanto para as 9 funções da Missa Comum quanto para as 15 da Missa
    Solene (ou muitos nomes em uma função): o bloco inteiro fica dentro da área
    útil de 1080x1080, sem cortar o topo ou a base.
    """
    escala = 1.0
    while True:
        linhas, altura_total, largura_maxima = _montar_layout(conteudo, tamanho_fonte, escala)
        coube = (
            altura_total <= ALTURA_DISPONIVEL + 0.5
            and largura_maxima <= LARGURA_CONTEUDO + 0.5
        )
        if coube or escala <= 0.28:
            return linhas, altura_total
        escala *= 0.94


def _desenhar_layout(
    imagem: Image.Image,
    linhas: Sequence[_LinhaCard],
    altura_total: float,
    cor_texto: tuple[int, int, int],
    cor_destaque: tuple[int, int, int],
) -> None:
    """Desenha as linhas do layout na imagem (bloco centralizado na vertical)."""
    desenho = ImageDraw.Draw(imagem)
    y = max(float(MARGEM_Y), (TAMANHO_CARD - altura_total) / 2.0)
    centro_x = TAMANHO_CARD / 2.0

    for linha in linhas:
        if linha.divisor:
            centro_y = y + linha.avanco / 2.0
            raio = max(4.0, linha.avanco * 0.24)
            espessura = max(1, round(linha.avanco * 0.07))
            afastamento = raio * 2.4
            desenho.line(
                [(MARGEM_X, centro_y), (centro_x - afastamento, centro_y)],
                fill=cor_destaque,
                width=espessura,
            )
            desenho.line(
                [(centro_x + afastamento, centro_y), (TAMANHO_CARD - MARGEM_X, centro_y)],
                fill=cor_destaque,
                width=espessura,
            )
            desenho.polygon(
                [
                    (centro_x, centro_y - raio),
                    (centro_x + raio, centro_y),
                    (centro_x, centro_y + raio),
                    (centro_x - raio, centro_y),
                ],
                fill=cor_destaque,
            )
        elif linha.segmentos:
            fontes = [
                (txt, _carregar_fonte(tam, tipo))
                for txt, tipo, tam in linha.segmentos
            ]
            largura = sum(fonte.getlength(txt) for txt, fonte in fontes)
            if linha.alinhamento == "centro":
                x = (TAMANHO_CARD - largura) / 2.0
            else:
                x = linha.x
            subida = max(fonte.getmetrics()[0] for _, fonte in fontes)
            linha_base = y + subida
            for txt, fonte in fontes:
                desenho.text((x, linha_base), txt, font=fonte, fill=cor_texto, anchor="ls")
                x += fonte.getlength(txt)
        y += linha.avanco


# ---------------------------------------------------------------------------
# Geração dos fundos padrão (1080x1080, apenas Pillow)
# ---------------------------------------------------------------------------

def _gradiente_linear(
    tamanho: int,
    cor_inicio: tuple[int, int, int],
    cor_fim: tuple[int, int, int],
    angulo: float = 0.0,
) -> Image.Image:
    """Gradiente linear suave em RGBA (ângulo 0 = topo→base; positivo inclina para a direita).

    A máscara é calculada por projeção diagonal numa grade 256x256 (sem rotação
    de imagem, que deixaria cantos e emendas visíveis) e depois ampliada.
    """
    lado = 256
    rad = math.radians(angulo)
    dx, dy = math.sin(rad), math.cos(rad)
    cantos = (0.0, dx, dy, dx + dy)
    minimo, faixa = min(cantos), (max(cantos) - min(cantos)) or 1.0
    dados = bytearray(lado * lado)
    for y in range(lado):
        base_y = (y / (lado - 1)) * dy - minimo
        inicio = y * lado
        for x in range(lado):
            t = ((x / (lado - 1)) * dx + base_y) / faixa
            dados[inicio + x] = int(round(max(0.0, min(1.0, t)) * 255))
    mascara = Image.frombytes("L", (lado, lado), bytes(dados))
    mascara = mascara.resize((tamanho, tamanho), Image.Resampling.BICUBIC)
    return ImageOps.colorize(mascara, black=cor_inicio, white=cor_fim).convert("RGBA")


def _luz_radial(
    tamanho: int,
    centro: tuple[float, float],
    raio: float,
    cor: tuple[int, int, int],
    intensidade: float,
) -> Image.Image:
    """Camada RGBA com um brilho radial suave: máximo no centro e zero exatamente no raio.

    A máscara é calculada por distância (queda quadrática suave), evitando as
    emendas quadradas do ``Image.radial_gradient`` nas bordas do raio.
    """
    raio = int(max(2, raio))
    lado = 192
    intensidade = max(0.0, min(1.0, float(intensidade)))
    dados = bytearray(lado * lado)
    for y in range(lado):
        dy = (y + 0.5) / lado * 2.0 - 1.0
        for x in range(lado):
            dx = (x + 0.5) / lado * 2.0 - 1.0
            d2 = dx * dx + dy * dy
            if d2 < 1.0:
                dados[y * lado + x] = int(round(((1.0 - d2) ** 2) * intensidade * 255))
    gradiente = Image.frombytes("L", (lado, lado), bytes(dados))
    gradiente = gradiente.resize((raio * 2, raio * 2), Image.Resampling.BICUBIC)
    mascara = Image.new("L", (tamanho, tamanho), 0)
    mascara.paste(gradiente, (int(centro[0] - raio), int(centro[1] - raio)))
    camada = Image.new("RGBA", (tamanho, tamanho), tuple(cor) + (0,))
    camada.putalpha(mascara)
    return camada


def _colar_rgba(destino: Image.Image, tile: Image.Image, x: int, y: int) -> None:
    """Cola um tile RGBA sobre ``destino`` (RGBA) com composição alfa, aceitando recortes."""
    x0, y0 = max(0, x), max(0, y)
    x1 = min(destino.width, x + tile.width)
    y1 = min(destino.height, y + tile.height)
    if x1 <= x0 or y1 <= y0:
        return
    recorte = tile.crop((x0 - x, y0 - y, x1 - x, y1 - y))
    regiao = destino.crop((x0, y0, x1, y1))
    destino.paste(Image.alpha_composite(regiao, recorte), (x0, y0))


def _adicionar_brilhos(
    tamanho: int,
    rng: random.Random,
    quantidade: int,
    cor: tuple[int, int, int],
    raio_min: float,
    raio_max: float,
    alpha_min: int,
    alpha_max: int,
    desfoque: float,
) -> Image.Image:
    """Camada RGBA com círculos de luz suaves (efeito bokeh)."""
    camada = Image.new("RGBA", (tamanho, tamanho), tuple(cor) + (0,))
    desenho = ImageDraw.Draw(camada)
    for _ in range(quantidade):
        x = rng.uniform(0, tamanho)
        y = rng.uniform(0, tamanho)
        r = rng.uniform(raio_min, raio_max)
        alpha = int(rng.uniform(alpha_min, alpha_max))
        desenho.ellipse((x - r, y - r, x + r, y + r), fill=tuple(cor) + (alpha,))
    if desfoque > 0:
        camada = camada.filter(ImageFilter.GaussianBlur(desfoque))
    return camada


def _folha_em(
    camada: Image.Image,
    cx: float,
    cy: float,
    comprimento: float,
    largura: float,
    angulo: float,
    cor: tuple[int, int, int],
    alpha: int,
    alpha_nervura: int,
) -> None:
    """Desenha uma folha estilizada (elipse + nervuras) rotacionada, centrada em (cx, cy)."""
    margem = 8
    comp, larg = int(comprimento), int(largura)
    tile = Image.new("RGBA", (comp + 2 * margem, larg + 2 * margem), tuple(cor) + (0,))
    d = ImageDraw.Draw(tile)
    d.ellipse((margem, margem, margem + comp, margem + larg), fill=tuple(cor) + (alpha,))
    cy_tile = margem + larg / 2.0
    cor_nervura = tuple(cor) + (alpha_nervura,)
    d.line(
        [(margem + comp * 0.05, cy_tile), (margem + comp * 0.95, cy_tile)],
        fill=cor_nervura,
        width=max(2, round(larg * 0.028)),
    )
    espessura_veia = max(1, round(larg * 0.016))
    for frac in (0.28, 0.40, 0.52, 0.64, 0.76):
        x = margem + comp * frac
        abertura = larg * 0.34 * math.sin(math.pi * frac) + 4
        avanco = comp * 0.085
        d.line([(x, cy_tile), (x + avanco, cy_tile - abertura)], fill=cor_nervura, width=espessura_veia)
        d.line([(x, cy_tile), (x + avanco, cy_tile + abertura)], fill=cor_nervura, width=espessura_veia)
    tile = tile.rotate(angulo, resample=Image.Resampling.BICUBIC, expand=True)
    _colar_rgba(camada, tile, round(cx - tile.width / 2), round(cy - tile.height / 2))


def _estrela(
    desenho: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    raio: float,
    cor: tuple[int, int, int],
    alpha: int,
    ponta: float = 0.24,
) -> None:
    """Estrela de 4 pontas (faísca) preenchida."""
    pontos: list[tuple[float, float]] = []
    for i in range(8):
        angulo = math.pi / 4 * i - math.pi / 2
        r = raio if i % 2 == 0 else raio * ponta
        pontos.append((cx + r * math.cos(angulo), cy + r * math.sin(angulo)))
    desenho.polygon(pontos, fill=tuple(cor) + (alpha,))


def _raios(
    tamanho: int,
    origem: tuple[float, float],
    quantidade: int,
    angulo_inicial: float,
    angulo_final: float,
    raio: float,
    cor: tuple[int, int, int],
    alpha_base: int,
    espessura_graus: float,
) -> Image.Image:
    """Leque de raios triangulares que partem de ``origem`` (ângulos em graus, tela)."""
    camada = Image.new("RGBA", (tamanho, tamanho), tuple(cor) + (0,))
    d = ImageDraw.Draw(camada)
    meia = math.radians(espessura_graus) / 2.0
    for i in range(quantidade):
        t = i / max(1, quantidade - 1)
        angulo = math.radians(angulo_inicial + (angulo_final - angulo_inicial) * t)
        alpha = int(alpha_base * (0.55 + 0.45 * math.sin(math.pi * t)))
        p1 = (origem[0] + raio * math.cos(angulo - meia), origem[1] + raio * math.sin(angulo - meia))
        p2 = (origem[0] + raio * math.cos(angulo + meia), origem[1] + raio * math.sin(angulo + meia))
        d.polygon([origem, p1, p2], fill=tuple(cor) + (alpha,))
    return camada


def _fundo_dourado_suave(tamanho: int = TAMANHO_CARD) -> Image.Image:
    """Litúrgico Dourado Suave: creme/dourado, bokeh, arcos e cruz em contorno."""
    rng = random.Random(101)
    base = _gradiente_linear(tamanho, (253, 247, 234), (226, 199, 146), angulo=28)
    base = Image.alpha_composite(
        base, _luz_radial(tamanho, (tamanho * 0.50, tamanho * 0.02), tamanho * 0.78, (255, 252, 242), 0.85)
    )
    base = Image.alpha_composite(
        base, _luz_radial(tamanho, (tamanho * 0.94, tamanho * 0.96), tamanho * 0.62, (196, 156, 86), 0.35)
    )
    base = Image.alpha_composite(
        base, _adicionar_brilhos(tamanho, rng, 18, (255, 249, 228), 26, 112, 30, 70, 16)
    )
    base = Image.alpha_composite(
        base, _adicionar_brilhos(tamanho, rng, 26, (255, 246, 214), 3, 9, 60, 120, 1.2)
    )

    # Arcos concêntricos discretos no canto superior esquerdo
    arcos = Image.new("RGBA", (tamanho, tamanho), (174, 136, 68, 0))
    d = ImageDraw.Draw(arcos)
    for r in (0.15, 0.23, 0.31, 0.39):
        rr = tamanho * r
        d.ellipse((-rr, -rr, rr, rr), outline=(174, 136, 68, 48), width=3)
    base = Image.alpha_composite(base, arcos)

    # Cruz latina em contorno fino, à direita, com preenchimento quase transparente
    cruz = Image.new("RGBA", (tamanho, tamanho), (170, 130, 60, 0))
    d = ImageDraw.Draw(cruz)
    cx = tamanho * 0.80
    topo = tamanho * 0.10
    altura = tamanho * 0.52
    braco = tamanho * 0.30
    barra = tamanho * 0.062
    y_braco = tamanho * 0.155
    pontos = [
        (cx - barra / 2, topo), (cx + barra / 2, topo),
        (cx + barra / 2, topo + y_braco), (cx + braco / 2, topo + y_braco),
        (cx + braco / 2, topo + y_braco + barra), (cx + barra / 2, topo + y_braco + barra),
        (cx + barra / 2, topo + altura), (cx - barra / 2, topo + altura),
        (cx - barra / 2, topo + y_braco + barra), (cx - braco / 2, topo + y_braco + barra),
        (cx - braco / 2, topo + y_braco), (cx - barra / 2, topo + y_braco),
    ]
    d.polygon(pontos, fill=(255, 250, 236, 30))
    d.line(pontos + [pontos[0]], fill=(170, 130, 60, 58), width=4, joint="curve")
    base = Image.alpha_composite(base, cruz)
    return base.convert("RGB")


def _fundo_verde_tempo_comum(tamanho: int = TAMANHO_CARD) -> Image.Image:
    """Verde Tempo Comum: verde profundo com luz suave e folhas discretas."""
    rng = random.Random(202)
    base = _gradiente_linear(tamanho, (26, 70, 54), (76, 130, 96), angulo=22)
    base = Image.alpha_composite(
        base, _luz_radial(tamanho, (tamanho * 0.22, tamanho * 0.18), tamanho * 0.72, (188, 228, 192), 0.42)
    )
    base = Image.alpha_composite(
        base, _luz_radial(tamanho, (tamanho * 0.88, tamanho * 0.92), tamanho * 0.62, (14, 50, 38), 0.55)
    )
    base = Image.alpha_composite(
        base, _adicionar_brilhos(tamanho, rng, 16, (214, 238, 206), 16, 72, 20, 52, 14)
    )

    folhas = Image.new("RGBA", (tamanho, tamanho), (206, 234, 196, 0))
    folhas_dados = (
        (0.86, 0.14, 0.42, 0.165, -32, 52, 86),
        (0.08, 0.88, 0.40, 0.155, 30, 46, 78),
        (0.94, 0.82, 0.30, 0.120, -58, 40, 70),
        (0.06, 0.26, 0.26, 0.105, 38, 34, 62),
    )
    for cx, cy, comp, larg, ang, alpha, alpha_veia in folhas_dados:
        _folha_em(
            folhas, tamanho * cx, tamanho * cy, tamanho * comp, tamanho * larg,
            ang, (206, 234, 196), alpha, alpha_veia,
        )
    base = Image.alpha_composite(base, folhas)

    # Hastes curvas bem suaves ligando as folhas ao canto
    hastes = Image.new("RGBA", (tamanho, tamanho), (196, 226, 186, 0))
    d = ImageDraw.Draw(hastes)
    for desloc in (0.0, 26.0):
        pontos = [
            (tamanho * (0.70 + desloc / tamanho), -20),
            (tamanho * 0.78, tamanho * 0.16),
            (tamanho * 0.86, tamanho * 0.34),
            (tamanho * 0.90, tamanho * 0.56),
        ]
        d.line(pontos, fill=(196, 226, 186, 44), width=5, joint="curve")
        pontos2 = [
            (-20, tamanho * 0.70),
            (tamanho * 0.14, tamanho * 0.76),
            (tamanho * 0.28, tamanho * 0.86),
            (tamanho * 0.46, tamanho * 0.94),
        ]
        d.line(pontos2, fill=(196, 226, 186, 40), width=5, joint="curve")
    base = Image.alpha_composite(base, hastes)
    return base.convert("RGB")


def _fundo_azul_mariano(tamanho: int = TAMANHO_CARD) -> Image.Image:
    """Azul Mariano: azul profundo, halo discreto e estrelas suaves."""
    rng = random.Random(303)
    base = _gradiente_linear(tamanho, (20, 46, 92), (60, 106, 168), angulo=18)
    base = Image.alpha_composite(
        base, _luz_radial(tamanho, (tamanho * 0.5, tamanho * 0.26), tamanho * 0.82, (176, 204, 246), 0.44)
    )
    base = Image.alpha_composite(
        base, _luz_radial(tamanho, (tamanho * 0.5, -tamanho * 0.04), tamanho * 0.55, (255, 246, 222), 0.30)
    )

    # Halo discreto atrás do cabeçalho
    halo = Image.new("RGBA", (tamanho, tamanho), (255, 240, 200, 0))
    d = ImageDraw.Draw(halo)
    hx, hy = tamanho * 0.5, tamanho * 0.15
    for r, alpha in ((0.185, 46), (0.215, 34), (0.245, 24)):
        rr = tamanho * r
        d.ellipse((hx - rr, hy - rr, hx + rr, hy + rr), outline=(255, 240, 200, alpha), width=4)
    base = Image.alpha_composite(base, halo)

    # Estrelas (manto de Nossa Senhora): faíscas de 4 pontas + pontinhos
    estrelas = Image.new("RGBA", (tamanho, tamanho), (255, 248, 224, 0))
    d = ImageDraw.Draw(estrelas)
    for _ in range(9):
        _estrela(
            d, rng.uniform(0.06, 0.94) * tamanho, rng.uniform(0.08, 0.92) * tamanho,
            rng.uniform(11, 23), (255, 248, 224), int(rng.uniform(95, 150)),
        )
    for _ in range(30):
        _estrela(
            d, rng.uniform(0.04, 0.96) * tamanho, rng.uniform(0.04, 0.96) * tamanho,
            rng.uniform(4, 9), (255, 240, 200), int(rng.uniform(60, 115)),
        )
    for _ in range(34):
        x, y = rng.uniform(0, tamanho), rng.uniform(0, tamanho)
        r = rng.uniform(1.0, 2.4)
        d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 248, 224, int(rng.uniform(40, 90))))
    base = Image.alpha_composite(base, estrelas.filter(ImageFilter.GaussianBlur(0.7)))
    return base.convert("RGB")


def _fundo_branco_festivo(tamanho: int = TAMANHO_CARD) -> Image.Image:
    """Branco Festivo: marfim com raios dourados suaves, bokeh e arcos no canto."""
    rng = random.Random(404)
    base = _gradiente_linear(tamanho, (255, 253, 248), (235, 225, 204), angulo=24)
    base = Image.alpha_composite(
        base, _luz_radial(tamanho, (tamanho * 0.5, -tamanho * 0.02), tamanho * 0.86, (255, 255, 255), 0.90)
    )

    # Leque de raios dourados partindo do topo
    raios = _raios(
        tamanho, (tamanho * 0.5, -tamanho * 0.16), 26, 14, 166, 1750, (214, 172, 88), 38, 1.5
    )
    base = Image.alpha_composite(base, raios.filter(ImageFilter.GaussianBlur(2.2)))

    base = Image.alpha_composite(
        base, _adicionar_brilhos(tamanho, rng, 24, (255, 232, 178), 4, 15, 70, 140, 1.0)
    )
    base = Image.alpha_composite(
        base, _adicionar_brilhos(tamanho, rng, 10, (255, 245, 218), 44, 116, 26, 54, 18)
    )

    # Arcos concêntricos discretos no canto inferior direito
    arcos = Image.new("RGBA", (tamanho, tamanho), (196, 156, 82, 0))
    d = ImageDraw.Draw(arcos)
    cx, cy = tamanho * 1.03, tamanho * 1.03
    for r in (0.16, 0.24, 0.32, 0.40):
        rr = tamanho * r
        d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), outline=(196, 156, 82, 46), width=4)
    base = Image.alpha_composite(base, arcos)
    return base.convert("RGB")


def _fundo_roxo_quaresma_advento(tamanho: int = TAMANHO_CARD) -> Image.Image:
    """Roxo Quaresma / Advento: roxo profundo, raios suaves, estrelas e arcos dourados."""
    rng = random.Random(505)
    base = _gradiente_linear(tamanho, (42, 22, 78), (106, 66, 154), angulo=24)
    base = Image.alpha_composite(
        base, _luz_radial(tamanho, (tamanho * 0.5, tamanho * 0.06), tamanho * 0.82, (214, 196, 250), 0.42)
    )
    base = Image.alpha_composite(
        base, _luz_radial(tamanho, (tamanho * 0.9, tamanho * 0.94), tamanho * 0.60, (22, 10, 44), 0.55)
    )

    # Feixes discretos de luz descendo do topo (Advento / Quaresma)
    raios = _raios(
        tamanho, (tamanho * 0.5, -tamanho * 0.18), 18, 22, 158, 1750, (226, 206, 250), 26, 1.8
    )
    base = Image.alpha_composite(base, raios.filter(ImageFilter.GaussianBlur(2.6)))

    base = Image.alpha_composite(
        base, _adicionar_brilhos(tamanho, rng, 16, (228, 214, 250), 18, 82, 20, 48, 14)
    )

    # Estrelas suaves (lembrança do Advento)
    estrelas = Image.new("RGBA", (tamanho, tamanho), (255, 248, 228, 0))
    d = ImageDraw.Draw(estrelas)
    for _ in range(8):
        _estrela(
            d, rng.uniform(0.08, 0.92) * tamanho, rng.uniform(0.10, 0.90) * tamanho,
            rng.uniform(10, 20), (255, 248, 228), int(rng.uniform(70, 115)),
        )
    for _ in range(22):
        x, y = rng.uniform(0, tamanho), rng.uniform(0, tamanho)
        r = rng.uniform(1.0, 2.2)
        d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 248, 228, int(rng.uniform(35, 80))))
    base = Image.alpha_composite(base, estrelas.filter(ImageFilter.GaussianBlur(0.6)))

    # Arcos concêntricos discretos no canto inferior direito
    arcos = Image.new("RGBA", (tamanho, tamanho), (208, 176, 110, 0))
    d = ImageDraw.Draw(arcos)
    cx, cy = tamanho * 1.02, tamanho * 1.02
    for r in (0.16, 0.24, 0.32, 0.40):
        rr = tamanho * r
        d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), outline=(208, 176, 110, 44), width=4)
    base = Image.alpha_composite(base, arcos)
    return base.convert("RGB")


def _fundo_vermelho_festa_martir(tamanho: int = TAMANHO_CARD) -> Image.Image:
    """Vermelho Festa / Martírio: vermelho profundo, raios dourados, cruz e arcos discretos."""
    rng = random.Random(606)
    base = _gradiente_linear(tamanho, (108, 20, 30), (196, 62, 48), angulo=20)
    base = Image.alpha_composite(
        base, _luz_radial(tamanho, (tamanho * 0.5, tamanho * 0.04), tamanho * 0.80, (255, 214, 178), 0.38)
    )
    base = Image.alpha_composite(
        base, _luz_radial(tamanho, (tamanho * 0.10, tamanho * 0.95), tamanho * 0.62, (74, 10, 18), 0.58)
    )

    # Raios dourados suaves partindo do topo (Pentecostes / martírio)
    raios = _raios(
        tamanho, (tamanho * 0.5, -tamanho * 0.16), 22, 18, 162, 1700, (255, 206, 128), 34, 1.6
    )
    base = Image.alpha_composite(base, raios.filter(ImageFilter.GaussianBlur(2.0)))

    base = Image.alpha_composite(
        base, _adicionar_brilhos(tamanho, rng, 18, (255, 224, 180), 14, 72, 22, 56, 12)
    )
    base = Image.alpha_composite(
        base, _adicionar_brilhos(tamanho, rng, 20, (255, 236, 204), 3, 8, 60, 120, 1.0)
    )

    # Cruz latina discreta em dourado no canto superior esquerdo (Ramos / Paixão)
    cruz = Image.new("RGBA", (tamanho, tamanho), (255, 224, 170, 0))
    d = ImageDraw.Draw(cruz)
    cx = tamanho * 0.18
    topo = tamanho * 0.10
    altura = tamanho * 0.34
    braco = tamanho * 0.20
    barra = tamanho * 0.040
    y_braco = tamanho * 0.085
    pontos = [
        (cx - barra / 2, topo), (cx + barra / 2, topo),
        (cx + barra / 2, topo + y_braco), (cx + braco / 2, topo + y_braco),
        (cx + braco / 2, topo + y_braco + barra), (cx + barra / 2, topo + y_braco + barra),
        (cx + barra / 2, topo + altura), (cx - barra / 2, topo + altura),
        (cx - barra / 2, topo + y_braco + barra), (cx - braco / 2, topo + y_braco + barra),
        (cx - braco / 2, topo + y_braco), (cx - barra / 2, topo + y_braco),
    ]
    d.polygon(pontos, fill=(255, 232, 190, 24))
    d.line(pontos + [pontos[0]], fill=(255, 226, 172, 54), width=4, joint="curve")
    base = Image.alpha_composite(base, cruz)

    # Arcos concêntricos discretos no canto inferior direito
    arcos = Image.new("RGBA", (tamanho, tamanho), (255, 208, 140, 0))
    d = ImageDraw.Draw(arcos)
    cx_a, cy_a = tamanho * 1.03, tamanho * 1.03
    for r in (0.16, 0.24, 0.32, 0.40):
        rr = tamanho * r
        d.ellipse((cx_a - rr, cy_a - rr, cx_a + rr, cy_a + rr), outline=(255, 208, 140, 44), width=4)
    base = Image.alpha_composite(base, arcos)
    return base.convert("RGB")


def _listar_imagens_pasta(pasta: Path) -> list[Path]:
    if not pasta.is_dir():
        return []
    return sorted(
        (p for p in pasta.iterdir() if p.is_file() and p.suffix.lower() in EXTENSOES_IMAGEM),
        key=lambda p: p.name.lower(),
    )


def _ordenar_fundos(caminhos: Iterable[Path]) -> list[Path]:
    """Fundos padrão primeiro (na ordem de FUNDOS_PADRAO); demais em ordem alfabética."""
    ordem = {nome: i for i, (nome, _) in enumerate(FUNDOS_PADRAO)}
    return sorted(caminhos, key=lambda p: (ordem.get(p.name, len(ordem)), p.name.lower()))


def fundo_padrao_por_cor(cor: str) -> str:
    """Nome do arquivo de fundo padrão associado à cor litúrgica."""
    return liturgia.FUNDO_POR_COR.get(cor, liturgia.FUNDO_POR_COR[liturgia.COR_VERDE])


def gerar_fundos_padrao(
    pasta_fundos: str | Path | None = None, forcar: bool = False
) -> list[Path]:
    """Garante os fundos padrão (1080x1080) em ``fundos/``.

    - Gera somente os arquivos padrão que ainda não existem na pasta, sem
      sobrescrever nem apagar imagens do usuário. Assim garante os fundos das
      4 cores litúrgicas (Verde, Roxo, Branco/Dourado e Vermelho) mesmo em
      pastas que já tinham versões antigas.
    - ``forcar=True``: (re)gera todos os fundos padrão da lista ``FUNDOS_PADRAO``.

    Retorna a lista de imagens da pasta (padrões primeiro, na ordem definida).
    """
    pasta = Path(pasta_fundos) if pasta_fundos is not None else PASTA_FUNDOS
    pasta.mkdir(parents=True, exist_ok=True)

    geradores: dict[str, Callable[[int], Image.Image]] = {
        "verde_tempo_comum.png": _fundo_verde_tempo_comum,
        "roxo_quaresma_advento.png": _fundo_roxo_quaresma_advento,
        "branco_festivo.png": _fundo_branco_festivo,
        "vermelho_festa_martir.png": _fundo_vermelho_festa_martir,
        "liturgico_dourado_suave.png": _fundo_dourado_suave,
        "azul_mariano.png": _fundo_azul_mariano,
    }
    for nome, _exibicao in FUNDOS_PADRAO:
        if not forcar and (pasta / nome).is_file():
            continue
        geradores[nome](TAMANHO_CARD).save(pasta / nome, format="PNG")
    return _ordenar_fundos(_listar_imagens_pasta(pasta))


# ---------------------------------------------------------------------------
# Card da escala
# ---------------------------------------------------------------------------

def _caminho_fundo_padrao() -> Path:
    """Garante os fundos padrão em ``fundos/`` e escolhe o primeiro (dourado)."""
    caminhos = gerar_fundos_padrao()
    if not caminhos:
        raise RuntimeError("Não foi possível preparar os fundos padrão em 'fundos/'.")
    for caminho in caminhos:
        if caminho.name == FUNDOS_PADRAO[0][0]:
            return caminho
    return caminhos[0]


def _carregar_fundo(caminho_fundo: Any) -> Image.Image:
    """Abre o fundo e devolve uma imagem RGB 1080x1080 (redimensionada e cortada)."""
    if isinstance(caminho_fundo, Image.Image):
        imagem = caminho_fundo.copy()
    else:
        if caminho_fundo is None or not str(caminho_fundo).strip():
            caminho = _caminho_fundo_padrao()
        else:
            caminho = Path(caminho_fundo)
            if not caminho.exists():
                alternativa = PASTA_FUNDOS / caminho
                if alternativa.exists():
                    caminho = alternativa
                else:
                    raise FileNotFoundError(f"Imagem de fundo não encontrada: {caminho_fundo}")
        with Image.open(caminho) as aberta:
            imagem = ImageOps.exif_transpose(aberta)
            imagem.load()
            imagem = imagem.copy()

    if imagem.mode == "P" and "transparency" in imagem.info:
        imagem = imagem.convert("RGBA")
    if imagem.mode in ("RGBA", "LA"):
        rgba = imagem.convert("RGBA")
        branco = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
        imagem = Image.alpha_composite(branco, rgba)
    imagem = imagem.convert("RGB")
    return ImageOps.fit(
        imagem,
        (TAMANHO_CARD, TAMANHO_CARD),
        method=Image.Resampling.LANCZOS,
        centering=(0.5, 0.5),
    )


def _aplicar_pelicula(
    imagem: Image.Image, cor_texto_rgb: tuple[int, int, int], opacidade: float
) -> tuple[Image.Image, tuple[int, int, int]]:
    """Aplica a película semitransparente (branca para texto escuro, escura para texto claro)."""
    if _luminancia(cor_texto_rgb) < 128:
        cor_pelicula = COR_PELICULA_CLARA
    else:
        cor_pelicula = COR_PELICULA_ESCURA
    opacidade = max(0.0, min(1.0, float(opacidade)))
    if opacidade <= 0:
        return imagem.copy(), cor_pelicula
    pelicula = Image.new("RGB", imagem.size, cor_pelicula)
    return Image.blend(imagem, pelicula, opacidade), cor_pelicula


def gerar_imagem_escala(
    dados_escala: dict[str, Any],
    caminho_fundo: str | Path | Image.Image | None = None,
    opacidade_pelicula: float = 0.45,
    cor_texto: str | tuple[int, int, int] = "preto",
    tamanho_fonte: float = 38,
) -> tuple[Image.Image, bytes]:
    """Gera o card da escala pronto para o WhatsApp.

    Parâmetros
    ----------
    dados_escala:
        Dicionário no formato descrito no topo do módulo (aceita ``funcoes`` ou
        ``funcoes_json`` com o mesmo conteúdo de uma linha de ``listar_escalas``).
    caminho_fundo:
        Caminho da imagem de fundo (PNG/JPG/WEBP...). Pode ser só o nome de um
        arquivo de ``fundos/``, um objeto PIL ``Image`` ou ``None`` (usa o fundo
        padrão, gerando os 4 fundos em ``fundos/`` se a pasta estiver vazia).
        Qualquer proporção é redimensionada e cortada centralmente para 1080x1080.
    opacidade_pelicula:
        0.0 a 1.0 (padrão 0.45). Branca quando o texto é escuro; escura quando
        o texto é claro (ex.: ``cor_texto="branco"``).
    cor_texto:
        Nome ("preto", "branco", "azul-marinho", "vinho"...) ou hexadecimal
        "#RRGGBB".
    tamanho_fonte:
        Tamanho base em pixels (padrão 38). Se o conteúdo não couber no card
        (muitos nomes), a fonte é reduzida automaticamente na medida necessária.

    Retorno
    -------
    tuple[PIL.Image.Image, bytes]
        A imagem final (RGB, 1080x1080) e os bytes do PNG prontos para
        ``st.download_button``.
    """
    if not isinstance(dados_escala, dict):
        raise TypeError("dados_escala deve ser um dicionário com os dados da escala.")
    try:
        fonte = float(tamanho_fonte)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"tamanho_fonte inválido: {tamanho_fonte!r}") from exc
    if fonte <= 0:
        raise ValueError("tamanho_fonte deve ser maior que zero.")
    try:
        opacidade = float(opacidade_pelicula)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"opacidade_pelicula inválida: {opacidade_pelicula!r}") from exc
    cor_rgb = _resolver_cor_texto(cor_texto)

    fundo = _carregar_fundo(caminho_fundo)
    imagem, _ = _aplicar_pelicula(fundo, cor_rgb, opacidade)

    conteudo = _preparar_conteudo(dados_escala)
    linhas, altura_total = _calcular_layout(conteudo, fonte)
    _desenhar_layout(imagem, linhas, altura_total, cor_rgb, _cor_destaque(cor_rgb))

    buffer = io.BytesIO()
    imagem.save(buffer, format="PNG", optimize=True)
    return imagem, buffer.getvalue()


def gerar_card_individual(
    nome: Any,
    funcao: Any,
    data_missa: Any,
    dia_semana: Any = "",
    capela: Any = "",
    *,
    horario: Any = "",
    observacoes: Any = "",
    foto: Any = None,
) -> tuple[Image.Image, bytes]:
    """Gera um card individual (1080x1080) para avisar os pais pelo WhatsApp.

    Mostra a foto/avatar do coroinha (círculo com borda dourada), o nome, a
    função, a data com dia da semana/horário e a capela. ``foto`` aceita
    caminho, bytes, imagem PIL ou ``None`` (usa o avatar de iniciais).
    """
    nome_txt = _limpar_espacos(nome) or "Coroinha"
    funcao_txt = _limpar_espacos(funcao) or "Servir"
    capela_txt = _limpar_espacos(capela)
    horario_txt = _limpar_espacos(horario)
    obs_txt = _limpar_espacos(observacoes)
    data_fmt, dia_sugerido = _interpretar_data(data_missa)
    dia_txt = _limpar_espacos(dia_semana) or (dia_sugerido or "")
    data_txt = " - ".join(parte for parte in (data_fmt, dia_txt) if parte)
    if horario_txt:
        data_txt = f"{data_txt} • {horario_txt}" if data_txt else horario_txt

    imagem = _fundo_destaque_bordo(TAMANHO_CARD).copy()
    desenho = ImageDraw.Draw(imagem)
    centro = TAMANHO_CARD / 2.0

    def texto_quebrado(
        texto: str,
        tamanho: int,
        tipo: str,
        cor: tuple[int, int, int],
        *,
        y: float,
        max_linhas: int = 2,
        largura_max: float = 900.0,
        tamanho_min: int = 26,
    ) -> float:
        atual = max(tamanho_min, int(tamanho))
        while True:
            fonte = _carregar_fonte(atual, tipo)
            linhas = _quebrar_por_palavras(
                texto, largura_max, lambda t: fonte.getlength(t)
            ) or [""]
            if len(linhas) <= max_linhas or atual <= tamanho_min:
                break
            atual = max(tamanho_min, int(atual * 0.92))
        fonte = _carregar_fonte(atual, tipo)
        linhas = linhas[:max_linhas]
        altura_linha = atual * 1.22
        for indice, linha in enumerate(linhas):
            desenho.text(
                (centro, y + altura_linha * (indice + 0.5)),
                linha,
                font=fonte,
                fill=cor,
                anchor="mm",
            )
        return y + altura_linha * len(linhas)

    dourado = (235, 200, 120)
    creme = (255, 247, 232)
    claro = (242, 225, 198)

    desenho.text(
        (centro, 78),
        "PASTORAL DOS COROINHAS",
        font=_carregar_fonte(28, "negrito"),
        fill=dourado,
        anchor="mm",
    )

    diametro = 300
    foto_imagem = _carregar_foto_destaque(foto, nome_txt)
    foto_circular = _foto_circular_destaque(foto_imagem, diametro)
    x_foto = (TAMANHO_CARD - diametro) / 2.0
    y_foto = 122.0
    desenho.ellipse(
        (x_foto - 10, y_foto - 10, x_foto + diametro + 10, y_foto + diametro + 10),
        outline=dourado,
        width=9,
    )
    imagem.paste(foto_circular, (int(x_foto), int(y_foto)), foto_circular)

    y = 468.0
    y = texto_quebrado(
        nome_txt, 60, "negrito", creme, y=y, max_linhas=2, largura_max=900
    )
    y += 14
    desenho.text(
        (centro, y),
        "FOI ESCALADO(A) PARA SERVIR",
        font=_carregar_fonte(27, "negrito"),
        fill=claro,
        anchor="mm",
    )
    y += 48
    y = texto_quebrado(
        funcao_txt, 68, "negrito", dourado, y=y, max_linhas=2, largura_max=900
    )
    y += 26
    if data_txt:
        y = texto_quebrado(
            data_txt, 42, "regular", creme, y=y, max_linhas=2, largura_max=920
        )
        y += 10
    if capela_txt:
        y = texto_quebrado(
            capela_txt, 36, "regular", claro, y=y, max_linhas=2, largura_max=900
        )
        y += 8
    if obs_txt and y < 970:
        texto_quebrado(
            f"Observações: {obs_txt}",
            28,
            "regular",
            claro,
            y=min(y, 960),
            max_linhas=2,
            largura_max=880,
            tamanho_min=20,
        )

    buffer = io.BytesIO()
    imagem.save(buffer, format="PNG", optimize=True)
    return imagem, buffer.getvalue()


# ---------------------------------------------------------------------------
# Pôster "Equipe Destaque do Mês"
# ---------------------------------------------------------------------------

def resolver_fundo_destaque(fundo: Any) -> str:
    """Resolve o fundo do pôster (nome, apelido ou número 1–3)."""
    if isinstance(fundo, int) and not isinstance(fundo, bool):
        if 1 <= fundo <= len(FUNDOS_DESTAQUE):
            return FUNDOS_DESTAQUE[fundo - 1]
        return FUNDOS_DESTAQUE[0]
    chave = _normalizar_chave(fundo)
    aliases = {
        "1": 0, "bordo": 0, "bordo & ouro": 0, "bordo e ouro": 0,
        "bordo dourado": 0, "vinho & ouro": 0, "vinho e ouro": 0,
        "2": 1, "azul": 1, "azul mariano": 1, "azul mariano & ouro": 1,
        "azul mariano e ouro": 1, "azul & ouro": 1, "azul e ouro": 1,
        "3": 2, "dourado": 2, "dourado & marfim": 2, "dourado e marfim": 2,
        "marfim": 2, "dourado real": 2,
    }
    return FUNDOS_DESTAQUE[aliases.get(chave, 0)]


def _resolver_mes(mes: Any) -> int:
    """Converte mês (1–12, texto numérico ou nome em português) em 1–12."""
    if isinstance(mes, int) and not isinstance(mes, bool):
        if 1 <= mes <= 12:
            return mes
        raise ValueError(f"Mês inválido: {mes!r}. Use 1 a 12 ou o nome do mês.")
    chave = _normalizar_chave(mes)
    if chave.isdigit():
        numero = int(chave)
        if 1 <= numero <= 12:
            return numero
        raise ValueError(f"Mês inválido: {mes!r}. Use 1 a 12 ou o nome do mês.")
    for indice, nome in enumerate(MESES_DESTAQUE, start=1):
        if _normalizar_chave(nome) == chave:
            return indice
    raise ValueError(f"Mês inválido: {mes!r}. Use 1 a 12 ou o nome do mês.")


def _titulo_mes_ano(mes: Any, ano: Any = None) -> str:
    """Devolve o título em caixa alta, ex.: ``DEZEMBRO/2026``."""
    if ano is None:
        ano = date.today().year
    try:
        ano_int = int(ano)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Ano inválido: {ano!r}.") from exc
    if ano_int <= 0:
        raise ValueError(f"Ano inválido: {ano!r}.")
    numero_mes = _resolver_mes(mes)
    return f"{MESES_DESTAQUE[numero_mes - 1].upper()}/{ano_int:04d}"


def _normalizar_destaques(destaques: Any) -> list[dict[str, Any]]:
    """Valida a lista de destaques (1 a 6) e devolve nome/categoria/foto."""
    if isinstance(destaques, (str, bytes, dict)) or destaques is None:
        raise ValueError(
            f"Informe uma lista com {MIN_DESTAQUES} a {MAX_DESTAQUES} destaques."
        )
    try:
        lista = list(destaques)
    except TypeError as exc:
        raise ValueError(
            f"Informe uma lista com {MIN_DESTAQUES} a {MAX_DESTAQUES} destaques."
        ) from exc
    if not (MIN_DESTAQUES <= len(lista) <= MAX_DESTAQUES):
        raise ValueError(
            f"O pôster aceita de {MIN_DESTAQUES} a {MAX_DESTAQUES} destaques "
            f"(recebido: {len(lista)})."
        )
    itens: list[dict[str, Any]] = []
    for bruto in lista:
        if isinstance(bruto, str):
            nome = _limpar_espacos(bruto)
            categoria = CATEGORIA_DESTAQUE_PADRAO
            foto = None
        elif isinstance(bruto, dict):
            nome = _limpar_espacos(
                bruto.get("nome") or bruto.get("name") or bruto.get("coroinha")
            )
            categoria = _limpar_espacos(
                bruto.get("categoria")
                or bruto.get("motivo")
                or bruto.get("titulo")
                or bruto.get("title")
            ) or CATEGORIA_DESTAQUE_PADRAO
            foto = bruto.get("foto")
        else:
            raise ValueError("Cada destaque deve ser um dicionário com 'nome' e 'categoria'.")
        if not nome:
            raise ValueError("Cada destaque precisa de um nome.")
        itens.append({"nome": nome, "categoria": categoria, "foto": foto})
    return itens


def _grade_destaques(quantidade: int) -> tuple[tuple[int, ...], int]:
    """Retorna a distribuição em linhas e o diâmetro da foto conforme a quantidade.

    1 a 3: uma linha; 4: 2+2; 5: 3+2; 6: 3+3.
    """
    try:
        qtd = int(quantidade)
    except (TypeError, ValueError) as exc:
        raise ValueError(
            f"O pôster aceita de {MIN_DESTAQUES} a {MAX_DESTAQUES} destaques."
        ) from exc
    if qtd not in _GRADE_DESTAQUE:
        raise ValueError(
            f"O pôster aceita de {MIN_DESTAQUES} a {MAX_DESTAQUES} destaques "
            f"(recebido: {quantidade})."
        )
    return _GRADE_DESTAQUE[qtd], _DIAMETRO_DESTAQUE[qtd]


def _iniciais_destaque(nome: str) -> str:
    palavras = [p for p in str(nome or "").split() if p]
    if not palavras:
        return "?"
    if len(palavras) == 1:
        return palavras[0][0].upper()
    return (palavras[0][0] + palavras[-1][0]).upper()


def _avatar_destaque(nome: str, lado: int = 480) -> Image.Image:
    base = _PALETA_AVATAR_DESTAQUE[
        int(hashlib.md5(str(nome).encode("utf-8")).hexdigest(), 16)
        % len(_PALETA_AVATAR_DESTAQUE)
    ]
    fundo = _misturar_cor(base, (255, 255, 255), 0.18)
    imagem = Image.new("RGB", (lado, lado), fundo)
    desenho = ImageDraw.Draw(imagem)
    margem = int(lado * 0.07)
    desenho.ellipse((margem, margem, lado - margem, lado - margem), fill=base)
    iniciais = _iniciais_destaque(nome)
    tamanho_fonte = int(lado * (0.36 if len(iniciais) == 1 else 0.30))
    fonte = _carregar_fonte(tamanho_fonte, "negrito")
    desenho.text(
        (lado / 2, lado / 2), iniciais, font=fonte,
        fill=(255, 255, 255), anchor="mm",
    )
    return imagem


def _carregar_foto_destaque(foto: Any, nome: str) -> Image.Image:
    """Aceita imagem PIL, bytes, caminho de arquivo ou None (avatar de iniciais)."""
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
        return _avatar_destaque(nome)
    imagem = ImageOps.exif_transpose(imagem)
    if imagem.mode == "P" and "transparency" in imagem.info:
        imagem = imagem.convert("RGBA")
    if imagem.mode in ("RGBA", "LA"):
        rgba = imagem.convert("RGBA")
        fundo = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
        imagem = Image.alpha_composite(fundo, rgba)
    return imagem.convert("RGB")


def _foto_circular_destaque(
    imagem: Image.Image, diametro: int, centering: tuple[float, float] = ENQUADRAMENTO_ROSTO
) -> Image.Image:
    """Recorta a foto em círculo com enquadramento focado no rosto."""
    recorte = ImageOps.fit(
        imagem.convert("RGB"),
        (diametro, diametro),
        method=Image.Resampling.LANCZOS,
        centering=centering,
    ).convert("RGBA")
    mascara = Image.new("L", (diametro * 2, diametro * 2), 0)
    ImageDraw.Draw(mascara).ellipse(
        (0, 0, diametro * 2 - 1, diametro * 2 - 1), fill=255
    )
    mascara = mascara.resize((diametro, diametro), Image.Resampling.LANCZOS)
    recorte.putalpha(mascara)
    return recorte


def _fundo_destaque_bordo(tamanho: int = TAMANHO_CARD) -> Image.Image:
    """Bordô & Ouro: vinho profundo com brilhos e raios dourados."""
    rng = random.Random(1201)
    base = _gradiente_linear(tamanho, (68, 8, 26), (146, 30, 50), angulo=20)
    base = Image.alpha_composite(
        base,
        _luz_radial(tamanho, (tamanho * 0.5, tamanho * 0.02), tamanho * 0.80, (255, 214, 150), 0.30),
    )
    base = Image.alpha_composite(
        base,
        _luz_radial(tamanho, (tamanho * 0.10, tamanho * 0.95), tamanho * 0.60, (30, 2, 12), 0.48),
    )
    raios = _raios(
        tamanho, (tamanho * 0.5, -tamanho * 0.15), 20, 20, 160, 1750,
        (255, 220, 160), 22, 1.6,
    )
    base = Image.alpha_composite(base, raios.filter(ImageFilter.GaussianBlur(2.2)))
    base = Image.alpha_composite(
        base, _adicionar_brilhos(tamanho, rng, 20, (255, 220, 150), 3, 10, 45, 100, 1.0)
    )
    base = Image.alpha_composite(
        base, _adicionar_brilhos(tamanho, rng, 10, (255, 225, 170), 40, 112, 18, 42, 16)
    )
    arcos = Image.new("RGBA", (tamanho, tamanho), (222, 182, 92, 0))
    d = ImageDraw.Draw(arcos)
    cx, cy = tamanho * 1.02, tamanho * 1.02
    for r in (0.16, 0.24, 0.32, 0.40):
        rr = tamanho * r
        d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), outline=(222, 182, 92, 48), width=4)
    base = Image.alpha_composite(base, arcos)
    return base.convert("RGB")


def _fundo_destaque_azul(tamanho: int = TAMANHO_CARD) -> Image.Image:
    """Azul Mariano & Ouro: azul profundo com estrelas e luz dourada."""
    rng = random.Random(1202)
    base = _gradiente_linear(tamanho, (14, 34, 78), (54, 100, 164), angulo=20)
    base = Image.alpha_composite(
        base,
        _luz_radial(tamanho, (tamanho * 0.5, tamanho * 0.04), tamanho * 0.82, (184, 208, 248), 0.38),
    )
    base = Image.alpha_composite(
        base,
        _luz_radial(tamanho, (tamanho * 0.5, -tamanho * 0.04), tamanho * 0.55, (255, 236, 190), 0.28),
    )
    base = Image.alpha_composite(
        base, _adicionar_brilhos(tamanho, rng, 18, (206, 222, 250), 18, 80, 18, 44, 14)
    )
    estrelas = Image.new("RGBA", (tamanho, tamanho), (255, 244, 212, 0))
    d = ImageDraw.Draw(estrelas)
    for _ in range(9):
        _estrela(
            d, rng.uniform(0.06, 0.94) * tamanho, rng.uniform(0.10, 0.92) * tamanho,
            rng.uniform(10, 21), (255, 244, 212), int(rng.uniform(80, 135)),
        )
    for _ in range(30):
        x, y = rng.uniform(0, tamanho), rng.uniform(0, tamanho)
        r = rng.uniform(1.0, 2.3)
        d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 244, 212, int(rng.uniform(35, 85))))
    base = Image.alpha_composite(base, estrelas.filter(ImageFilter.GaussianBlur(0.7)))
    arcos = Image.new("RGBA", (tamanho, tamanho), (222, 182, 92, 0))
    d = ImageDraw.Draw(arcos)
    cx, cy = tamanho * 0.02, tamanho * 1.02
    for r in (0.16, 0.24, 0.32, 0.40):
        rr = tamanho * r
        d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), outline=(222, 182, 92, 46), width=4)
    base = Image.alpha_composite(base, arcos)
    return base.convert("RGB")


def _fundo_destaque_dourado(tamanho: int = TAMANHO_CARD) -> Image.Image:
    """Dourado & Marfim: marfim luminoso com raios e arcos dourados."""
    rng = random.Random(1203)
    base = _gradiente_linear(tamanho, (255, 252, 244), (228, 202, 150), angulo=26)
    base = Image.alpha_composite(
        base,
        _luz_radial(tamanho, (tamanho * 0.5, -tamanho * 0.02), tamanho * 0.88, (255, 255, 255), 0.92),
    )
    raios = _raios(
        tamanho, (tamanho * 0.5, -tamanho * 0.16), 24, 14, 166, 1750,
        (214, 172, 88), 30, 1.5,
    )
    base = Image.alpha_composite(base, raios.filter(ImageFilter.GaussianBlur(2.2)))
    base = Image.alpha_composite(
        base, _adicionar_brilhos(tamanho, rng, 22, (255, 232, 178), 4, 14, 55, 115, 1.0)
    )
    base = Image.alpha_composite(
        base, _adicionar_brilhos(tamanho, rng, 10, (255, 245, 218), 44, 112, 22, 48, 16)
    )
    arcos = Image.new("RGBA", (tamanho, tamanho), (190, 148, 74, 0))
    d = ImageDraw.Draw(arcos)
    cx, cy = tamanho * 1.03, tamanho * 1.03
    for r in (0.16, 0.24, 0.32, 0.40):
        rr = tamanho * r
        d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), outline=(190, 148, 74, 52), width=4)
    base = Image.alpha_composite(base, arcos)
    return base.convert("RGB")


@lru_cache(maxsize=4)
def _fundo_destaque_rgb(nome_fundo: str) -> Image.Image:
    if nome_fundo == "Azul Mariano & Ouro":
        return _fundo_destaque_azul()
    if nome_fundo == "Dourado & Marfim":
        return _fundo_destaque_dourado()
    return _fundo_destaque_bordo()


def _largura_espacada(texto: str, fonte: Any, espacamento: float) -> float:
    if not texto:
        return 0.0
    return (
        sum(fonte.getlength(caractere) for caractere in texto)
        + espacamento * (len(texto) - 1)
    )


def _fonte_ajustada_largura(
    texto: str,
    tipo: str,
    tamanho_inicial: int,
    tamanho_minimo: int,
    largura_max: float,
) -> ImageFont.FreeTypeFont:
    inicial = max(int(tamanho_minimo), int(tamanho_inicial))
    minimo = max(8, int(tamanho_minimo))
    for tamanho in range(inicial, minimo - 1, -1):
        fonte = _carregar_fonte(tamanho, tipo)
        if fonte.getlength(texto) <= largura_max:
            return fonte
    return _carregar_fonte(minimo, tipo)


def _desenhar_texto_espacado(
    desenho: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    texto: str,
    fonte: Any,
    cor: Any,
    espacamento: float = 1.6,
    sombra: Any = None,
) -> None:
    x = cx - _largura_espacada(texto, fonte, espacamento) / 2.0
    for caractere in texto:
        if sombra is not None:
            desenho.text(
                (x + 1, cy + 2), caractere, font=fonte, fill=sombra, anchor="lm"
            )
        desenho.text((x, cy), caractere, font=fonte, fill=cor, anchor="lm")
        x += fonte.getlength(caractere) + espacamento


def _desenhar_divisor_destaque(
    desenho: ImageDraw.ImageDraw,
    cx: float,
    y: float,
    cor: Any,
    meia_largura: float = 190.0,
) -> None:
    desenho.line([(cx - meia_largura, y), (cx - 28, y)], fill=cor, width=3)
    desenho.line([(cx + 28, y), (cx + meia_largura, y)], fill=cor, width=3)
    raio = 9.0
    desenho.polygon(
        [(cx, y - raio), (cx + raio, y), (cx, y + raio), (cx - raio, y)],
        fill=cor,
    )
    for desloc in (-meia_largura - 14, meia_largura + 14):
        rr = 4.0
        desenho.polygon(
            [
                (cx + desloc, y - rr), (cx + desloc + rr, y),
                (cx + desloc, y + rr), (cx + desloc - rr, y),
            ],
            fill=cor,
        )


def _desenhar_moldura_destaque(
    desenho: ImageDraw.ImageDraw, cor_principal: Any, cor_secundaria: Any
) -> None:
    desenho.rounded_rectangle(
        (22, 22, TAMANHO_CARD - 22, TAMANHO_CARD - 22),
        radius=30, outline=cor_principal, width=3,
    )
    desenho.rounded_rectangle(
        (31, 31, TAMANHO_CARD - 31, TAMANHO_CARD - 31),
        radius=24, outline=cor_secundaria, width=1,
    )


def gerar_card_destaques_mes(
    destaques: Sequence[Any],
    mes: Any = None,
    ano: Any = None,
    fundo: Any = "Bordô & Ouro",
    capela: str = "Capela São Sebastião",
) -> tuple[Image.Image, bytes]:
    """Gera o pôster 1080x1080 da **Equipe Destaque do Mês**.

    Parâmetros
    ----------
    destaques:
        Lista de 1 a 6 itens. Cada item pode ser um dicionário com ``nome``,
        ``categoria`` (ou ``motivo``/``titulo``) e ``foto`` (bytes, caminho,
        imagem PIL ou ``None`` para avatar de iniciais), ou apenas o nome.
    mes:
        Mês do destaque (1–12, texto numérico ou nome em português).
    ano:
        Ano do destaque (padrão: ano atual).
    fundo:
        ``"Bordô & Ouro"``, ``"Azul Mariano & Ouro"`` ou ``"Dourado & Marfim"``
        (também aceita número 1–3 ou apelidos).
    capela:
        Nome exibido no cabeçalho após ``PASTORAL DOS COROINHAS •``.

    Retorna ``(imagem_pil, bytes_png)`` com a imagem RGB 1080x1080.
    """
    itens = _normalizar_destaques(destaques)
    rotulos_destaques = _mapa_nomes_curto(item["nome"] for item in itens)
    titulo_mes = _titulo_mes_ano(mes, ano)
    nome_fundo = resolver_fundo_destaque(fundo)
    tema_escuro = nome_fundo != "Dourado & Marfim"

    linhas, diametro = _grade_destaques(len(itens))
    raio = diametro / 2.0
    anel_pad = 16
    gap_y = 18.0
    base_nome = max(22, round(diametro * 0.125))
    altura_nome = base_nome + 8
    altura_faixa = max(30, round(diametro * 0.14))
    altura_celula = diametro + 2 * anel_pad + 6 + altura_nome + 6 + altura_faixa
    total_altura = len(linhas) * altura_celula + (len(linhas) - 1) * gap_y
    grade_topo = 188.0
    grade_base = 942.0
    inicio_y = grade_topo + max(0.0, (grade_base - grade_topo - total_altura) / 2.0)

    posicoes: list[dict[str, Any]] = []
    indice = 0
    for linha_idx, colunas in enumerate(linhas):
        gap_x = 0.0 if colunas <= 1 else (20.0 if colunas >= 3 else 36.0)
        largura_celula = (LARGURA_CONTEUDO - gap_x * (colunas - 1)) / colunas
        y_linha = inicio_y + linha_idx * (altura_celula + gap_y)
        for coluna in range(colunas):
            item = itens[indice]
            indice += 1
            cx = MARGEM_X + coluna * (largura_celula + gap_x) + largura_celula / 2.0
            cy = y_linha + anel_pad + raio
            posicoes.append(
                {
                    "item": item,
                    "cx": cx,
                    "cy": cy,
                    "largura_celula": largura_celula,
                    "y_nome": y_linha + diametro + 2 * anel_pad + 6 + altura_nome / 2.0,
                    "y_faixa": y_linha + diametro + 2 * anel_pad + 6 + altura_nome + 6,
                }
            )

    if tema_escuro:
        cor_cabecalho = (248, 232, 198, 255)
        cor_cabecalho_sombra = (32, 4, 14, 150)
        cor_titulo = (246, 208, 124, 255)
        cor_titulo_sombra = (46, 6, 18, 190)
        cor_nome = (255, 252, 245, 255)
        cor_nome_sombra = (30, 6, 14, 180)
        cor_rodape = (248, 230, 194, 255)
        cor_rodape_sombra = (30, 6, 14, 150)
        cor_ouro = (222, 182, 92, 255)
        cor_ouro_claro = (255, 234, 166, 255)
        cor_moldura = (222, 182, 92, 170)
        cor_moldura_2 = (255, 234, 166, 85)
        cor_sombra_foto = (0, 0, 0, 100)
    else:
        cor_cabecalho = (96, 54, 22, 255)
        cor_cabecalho_sombra = (255, 252, 244, 140)
        cor_titulo = (150, 100, 22, 255)
        cor_titulo_sombra = (255, 250, 236, 190)
        cor_nome = (94, 20, 38, 255)
        cor_nome_sombra = (255, 250, 236, 150)
        cor_rodape = (104, 62, 26, 255)
        cor_rodape_sombra = (255, 250, 236, 130)
        cor_ouro = (170, 124, 40, 255)
        cor_ouro_claro = (240, 208, 130, 255)
        cor_moldura = (170, 124, 40, 180)
        cor_moldura_2 = (240, 208, 130, 130)
        cor_sombra_foto = (60, 36, 10, 60)

    imagem = _fundo_destaque_rgb(nome_fundo).copy()

    # Sombra suave atrás de cada foto (uma única camada desfocada).
    sombra = Image.new("RGBA", imagem.size, (0, 0, 0, 0))
    ds = ImageDraw.Draw(sombra)
    raio_externo = raio + anel_pad
    for pos in posicoes:
        cx, cy = pos["cx"], pos["cy"]
        ds.ellipse(
            (cx - raio_externo, cy - raio_externo + 6,
             cx + raio_externo, cy + raio_externo + 6),
            fill=cor_sombra_foto,
        )
    sombra = sombra.filter(ImageFilter.GaussianBlur(10))
    imagem = Image.alpha_composite(imagem.convert("RGBA"), sombra).convert("RGB")

    desenho = ImageDraw.Draw(imagem, "RGBA")
    _desenhar_moldura_destaque(desenho, cor_moldura, cor_moldura_2)

    # ---- Cabeçalho ----
    nome_capela = _limpar_espacos(capela) or "Capela São Sebastião"
    texto_cabecalho = f"PASTORAL DOS COROINHAS • {nome_capela.upper()}"
    tam_cabecalho = 24
    espacamento_cabecalho = 1.6
    fonte_cabecalho = _carregar_fonte(tam_cabecalho, "negrito")
    while (
        tam_cabecalho > 14
        and _largura_espacada(texto_cabecalho, fonte_cabecalho, espacamento_cabecalho) > 960
    ):
        tam_cabecalho -= 1
        fonte_cabecalho = _carregar_fonte(tam_cabecalho, "negrito")
    _desenhar_texto_espacado(
        desenho, TAMANHO_CARD / 2.0, 58,
        texto_cabecalho, fonte_cabecalho, cor_cabecalho,
        espacamento_cabecalho, cor_cabecalho_sombra,
    )

    titulo = f"DESTAQUES DE {titulo_mes}"
    fonte_titulo = _fonte_ajustada_largura(titulo, "titulo", 62, 34, 900)
    desenho.text((542, 122), titulo, font=fonte_titulo, fill=cor_titulo_sombra, anchor="mm")
    desenho.text((540, 118), titulo, font=fonte_titulo, fill=cor_titulo, anchor="mm")
    _desenhar_divisor_destaque(desenho, TAMANHO_CARD / 2.0, 160, cor_ouro)

    # ---- Rodapé inspirador ----
    tam_rodape = 29
    fonte_rodape = _carregar_fonte(tam_rodape, "regular")
    linhas_rodape = _quebrar_por_palavras(
        FRASE_DESTAQUE_MES, 880, lambda t: fonte_rodape.getlength(t)
    )
    while len(linhas_rodape) > 2 and tam_rodape > 18:
        tam_rodape -= 1
        fonte_rodape = _carregar_fonte(tam_rodape, "regular")
        linhas_rodape = _quebrar_por_palavras(
            FRASE_DESTAQUE_MES, 880, lambda t: fonte_rodape.getlength(t)
        )
    if len(linhas_rodape) == 1:
        centros_rodape = [1000.0]
    else:
        centros_rodape = [978.0 + i * 34.0 for i in range(len(linhas_rodape))]
    for texto_linha, cy_linha in zip(linhas_rodape, centros_rodape):
        desenho.text(
            (TAMANHO_CARD / 2.0 + 1, cy_linha + 2), texto_linha,
            font=fonte_rodape, fill=cor_rodape_sombra, anchor="mm",
        )
        desenho.text(
            (TAMANHO_CARD / 2.0, cy_linha), texto_linha,
            font=fonte_rodape, fill=cor_rodape, anchor="mm",
        )

    # ---- Grade de fotos, nomes e faixas de categoria ----
    for pos in posicoes:
        item = pos["item"]
        cx, cy = pos["cx"], pos["cy"]
        largura_celula = pos["largura_celula"]

        # Borda dupla dourada
        desenho.ellipse(
            (cx - raio - 13, cy - raio - 13, cx + raio + 13, cy + raio + 13),
            outline=cor_ouro, width=5,
        )
        desenho.ellipse(
            (cx - raio - 6, cy - raio - 6, cx + raio + 6, cy + raio + 6),
            outline=cor_ouro_claro, width=3,
        )

        foto_original = _carregar_foto_destaque(item["foto"], item["nome"])
        foto_circular = _foto_circular_destaque(foto_original, diametro)
        imagem.paste(
            foto_circular,
            (round(cx - raio), round(cy - raio)),
            foto_circular,
        )

        nome_completo_item = " ".join(str(item["nome"] or "").split())
        texto_nome = (
            rotulos_destaques.get(
                nome_completo_item.casefold(),
                nome_curto_escala(nome_completo_item),
            )
            or "Coroinha"
        )
        fonte_nome = _fonte_ajustada_largura(
            texto_nome, "negrito", base_nome, max(15, base_nome - 12),
            largura_celula - 12,
        )
        desenho.text(
            (cx + 1, pos["y_nome"] + 2), texto_nome,
            font=fonte_nome, fill=cor_nome_sombra, anchor="mm",
        )
        desenho.text(
            (cx, pos["y_nome"]), texto_nome,
            font=fonte_nome, fill=cor_nome, anchor="mm",
        )

        texto_categoria = item["categoria"] or CATEGORIA_DESTAQUE_PADRAO
        tam_categoria = max(15, round(altura_faixa * 0.52))
        fonte_categoria = _fonte_ajustada_largura(
            texto_categoria, "negrito", tam_categoria, 12,
            largura_celula - 42,
        )
        largura_texto_cat = fonte_categoria.getlength(texto_categoria)
        largura_faixa = min(
            largura_celula - 8, max(largura_texto_cat + 30, 96)
        )
        x0 = cx - largura_faixa / 2.0
        x1 = cx + largura_faixa / 2.0
        y0 = pos["y_faixa"]
        y1 = y0 + altura_faixa
        desenho.rounded_rectangle(
            (x0 + 1, y0 + 2, x1 + 1, y1 + 2),
            radius=altura_faixa / 2.0, fill=(0, 0, 0, 70 if tema_escuro else 35),
        )
        desenho.rounded_rectangle(
            (x0, y0, x1, y1),
            radius=altura_faixa / 2.0,
            fill=(214, 172, 78, 255),
            outline=(255, 238, 186, 235),
            width=2,
        )
        desenho.text(
            (cx, (y0 + y1) / 2.0), texto_categoria,
            font=fonte_categoria, fill=(64, 28, 10, 255), anchor="mm",
        )

    buffer = io.BytesIO()
    imagem.save(buffer, format="PNG", optimize=True)
    return imagem, buffer.getvalue()


def montar_mensagem_destaques_mes(
    destaques: Sequence[Any], mes: Any = None, ano: Any = None
) -> str:
    """Mensagem pronta para copiar e colar no grupo dos pais."""
    itens = _normalizar_destaques(destaques)
    titulo_mes = _titulo_mes_ano(mes, ano)
    linhas = [
        f"🌟 *EQUIPE DESTAQUE DO MÊS — {titulo_mes}* 🌟",
        "",
        "Com muita alegria, parabenizamos toda a nossa equipe de coroinhas e "
        "cerimoniários pelo compromisso, pela alegria e pela fidelidade no "
        "serviço ao altar! 🙏",
    ]
    if itens:
        rotulos = _mapa_nomes_curto(item["nome"] for item in itens)
        linhas.append("")
        linhas.append("✨ *Destaques do mês:*")
        for item in itens:
            nome = " ".join(str(item["nome"] or "").split())
            linhas.append(
                f"• {rotulos.get(nome.casefold(), nome_curto_escala(nome))} — "
                f"{item['categoria']}"
            )
    linhas.extend(["", FRASE_DESTAQUE_MES])
    return "\n".join(linhas)


LARGURA_POSTER_PODIO = 1080
ALTURA_POSTER_PODIO = 1350


def _medalha_principal_texto(item: Mapping[str, Any]) -> str:
    medalhas = item.get("medalhas") or []
    if medalhas:
        primeira = medalhas[0]
        if isinstance(primeira, Mapping):
            nome = str(primeira.get("nome") or "").strip()
            if nome:
                return nome
        elif str(primeira).strip():
            return str(primeira).strip()
    progresso = item.get("proxima_medalha")
    if isinstance(progresso, Mapping) and str(progresso.get("nome") or "").strip():
        return f"Próxima: {str(progresso.get('nome')).strip()}"
    return "Sem medalha ainda"


def _quebrar_texto_duas_linhas(
    texto: str, fonte: Any, largura_max: float
) -> list[str]:
    palavras = texto.split()
    if not palavras:
        return [""]
    linhas: list[str] = []
    atual = ""
    for palavra in palavras:
        teste = f"{atual} {palavra}".strip()
        if not atual or fonte.getlength(teste) <= largura_max:
            atual = teste
        else:
            linhas.append(atual)
            atual = palavra
    if atual:
        linhas.append(atual)
    return linhas[:2]


def gerar_poster_podio(
    ranking: Sequence[Mapping[str, Any]],
    titulo: str = "Ranking & Performance",
    subtitulo: str = "Todo o período",
    capela: str = "Capela São Sebastião",
    fundo: Any = "Bordô & Ouro",
) -> tuple[Image.Image, bytes]:
    """Gera um pôster 1080x1350 do pódio do ranking para mural/WhatsApp.

    ``ranking`` deve estar na ordem do ranking (do 1º ao último) e cada item
    aceita ``nome``, ``foto``/``foto_path`` (bytes, caminho, PIL ou ``None``),
    ``serviu``, ``taxa_presenca``, ``medalhas`` e ``proxima_medalha``.
    """
    lista = [dict(item) for item in ranking if isinstance(item, Mapping)]
    if not lista:
        raise ValueError("Informe ao menos um coroinha/cerimoniário para o pôster do pódio.")
    top = [item for item in lista if int(item.get("serviu") or 0) > 0][:3]
    if not top:
        raise ValueError("Ainda não há missas servidas registradas para montar o pódio.")

    nome_fundo = resolver_fundo_destaque(fundo)
    tema_escuro = nome_fundo != "Dourado & Marfim"

    if tema_escuro:
        cor_cabecalho = (248, 232, 198, 255)
        cor_cabecalho_sombra = (32, 4, 14, 150)
        cor_titulo = (246, 208, 124, 255)
        cor_titulo_sombra = (46, 6, 18, 190)
        cor_nome = (255, 252, 245, 255)
        cor_nome_sombra = (30, 6, 14, 180)
        cor_texto = (248, 230, 194, 255)
        cor_texto_sombra = (30, 6, 14, 150)
        cor_ouro = (222, 182, 92, 255)
        cor_ouro_claro = (255, 234, 166, 255)
        cor_moldura = (222, 182, 92, 170)
        cor_moldura_2 = (255, 234, 166, 85)
        cor_cartao = (24, 8, 18, 150)
        cor_cartao_borda = (222, 182, 92, 165)
        cor_sombra_foto = (0, 0, 0, 110)
    else:
        cor_cabecalho = (96, 54, 22, 255)
        cor_cabecalho_sombra = (255, 252, 244, 140)
        cor_titulo = (150, 100, 22, 255)
        cor_titulo_sombra = (255, 250, 236, 190)
        cor_nome = (94, 20, 38, 255)
        cor_nome_sombra = (255, 250, 236, 150)
        cor_texto = (104, 62, 26, 255)
        cor_texto_sombra = (255, 250, 236, 130)
        cor_ouro = (170, 124, 40, 255)
        cor_ouro_claro = (240, 208, 130, 255)
        cor_moldura = (170, 124, 40, 180)
        cor_moldura_2 = (240, 208, 130, 130)
        cor_cartao = (255, 250, 238, 170)
        cor_cartao_borda = (170, 124, 40, 170)
        cor_sombra_foto = (60, 36, 10, 70)

    largura, altura = LARGURA_POSTER_PODIO, ALTURA_POSTER_PODIO
    fundo_img = _fundo_destaque_rgb(nome_fundo)
    imagem = ImageOps.fit(
        fundo_img, (largura, altura), method=Image.Resampling.LANCZOS
    ).convert("RGBA")

    desenho = ImageDraw.Draw(imagem, "RGBA")
    # Moldura dupla
    desenho.rounded_rectangle(
        (24, 24, largura - 24, altura - 24), radius=32,
        outline=cor_moldura, width=3,
    )
    desenho.rounded_rectangle(
        (34, 34, largura - 34, altura - 34), radius=24,
        outline=cor_moldura_2, width=1,
    )

    # ---- Cabeçalho ----
    nome_capela = _limpar_espacos(capela) or "Capela São Sebastião"
    texto_cabecalho = f"PASTORAL DOS COROINHAS • {nome_capela.upper()}"
    espacamento_cabecalho = 1.6
    fonte_cabecalho = _fonte_ajustada_largura(
        texto_cabecalho, "negrito", 24, 14, 960 - espacamento_cabecalho * max(len(texto_cabecalho) - 1, 0)
    )
    _desenhar_texto_espacado(
        desenho, largura / 2.0, 76, texto_cabecalho, fonte_cabecalho,
        cor_cabecalho, espacamento_cabecalho, cor_cabecalho_sombra,
    )
    titulo_txt = str(titulo or "Ranking & Performance").upper()
    fonte_titulo = _fonte_ajustada_largura(titulo_txt, "titulo", 60, 34, 920)
    desenho.text((largura / 2 + 2, 140), titulo_txt, font=fonte_titulo,
                 fill=cor_titulo_sombra, anchor="mm")
    desenho.text((largura / 2, 136), titulo_txt, font=fonte_titulo,
                 fill=cor_titulo, anchor="mm")
    subtitulo_txt = str(subtitulo or "Todo o período").upper()
    fonte_sub = _fonte_ajustada_largura(subtitulo_txt, "negrito", 30, 18, 900)
    desenho.text((largura / 2 + 1, 203), subtitulo_txt, font=fonte_sub,
                 fill=cor_titulo_sombra, anchor="mm")
    desenho.text((largura / 2, 200), subtitulo_txt, font=fonte_sub,
                 fill=cor_texto, anchor="mm")
    _desenhar_divisor_destaque(desenho, largura / 2.0, 244, cor_ouro)

    # ---- Pódio ----
    posicoes_podio = {0: 540, 1: 205, 2: 875}
    largura_cartao = {0: 314, 1: 288, 2: 288}
    topo_cartao = {0: 292, 1: 366, 2: 366}
    base_cartao = 840
    diametro = {0: 186, 1: 152, 2: 152}
    cores_medalha = {
        0: ((227, 178, 60, 255), (120, 82, 12, 255)),
        1: ((160, 170, 184, 255), (62, 72, 86, 255)),
        2: ((201, 138, 75, 255), (98, 58, 24, 255)),
    }
    rotulos_posicao = {0: "1º LUGAR", 1: "2º LUGAR", 2: "3º LUGAR"}
    itens_por_posicao = {indice: item for indice, item in enumerate(top)}
    rotulos_nomes = _mapa_nomes_curto(item.get("nome") or "" for item in top)

    for indice in (1, 0, 2):
        item = itens_por_posicao.get(indice)
        if item is None:
            continue
        cx = posicoes_podio[indice]
        larg = largura_cartao[indice]
        topo = topo_cartao[indice]
        # Cartão translúcido
        desenho.rounded_rectangle(
            (cx - larg / 2, topo, cx + larg / 2, base_cartao),
            radius=26, fill=cor_cartao, outline=cor_cartao_borda, width=2,
        )
        cor_medalha, cor_medalha_escura = cores_medalha[indice]
        # Faixa da posição no topo do cartão
        faixa_y0 = topo + 16
        faixa_y1 = faixa_y0 + 46
        desenho.rounded_rectangle(
            (cx - 88, faixa_y0, cx + 88, faixa_y1), radius=23,
            fill=cor_medalha, outline=cor_ouro_claro, width=2,
        )
        fonte_pos = _carregar_fonte(25, "negrito")
        desenho.text(
            (cx, (faixa_y0 + faixa_y1) / 2.0), rotulos_posicao[indice],
            font=fonte_pos, fill=cor_medalha_escura, anchor="mm",
        )
        # Foto circular com anel
        diam = diametro[indice]
        raio = diam / 2.0
        cy_foto = topo + 74 + 22 + raio
        foto_bruta = item.get("foto") or item.get("foto_path")
        nome_completo = " ".join(str(item.get("nome") or "").split())
        foto_original = _carregar_foto_destaque(foto_bruta, nome_completo or "Coroinha")
        foto_circular = _foto_circular_destaque(foto_original, diam)
        # Sombra
        sombra = Image.new("RGBA", imagem.size, (0, 0, 0, 0))
        ImageDraw.Draw(sombra).ellipse(
            (cx - raio - 12, cy_foto - raio - 12 + 8,
             cx + raio + 12, cy_foto + raio + 12 + 8),
            fill=cor_sombra_foto,
        )
        sombra = sombra.filter(ImageFilter.GaussianBlur(9))
        imagem = Image.alpha_composite(imagem, sombra)
        desenho = ImageDraw.Draw(imagem, "RGBA")
        desenho.ellipse(
            (cx - raio - 11, cy_foto - raio - 11, cx + raio + 11, cy_foto + raio + 11),
            outline=cor_medalha, width=5,
        )
        desenho.ellipse(
            (cx - raio - 5, cy_foto - raio - 5, cx + raio + 5, cy_foto + raio + 5),
            outline=cor_ouro_claro, width=2,
        )
        imagem.paste(foto_circular, (round(cx - raio), round(cy_foto - raio)), foto_circular)

        # Nome (até 2 linhas, com nome curto em colisão)
        texto_nome = rotulos_nomes.get(
            nome_completo.casefold(), nome_curto_escala(nome_completo)
        ) or "Coroinha"
        tam_nome = 33 if indice == 0 else 29
        fonte_nome = _carregar_fonte(tam_nome, "negrito")
        linhas_nome = _quebrar_texto_duas_linhas(texto_nome, fonte_nome, larg - 26)
        if len(linhas_nome) > 1:
            # Reduz um pouco para caber bem em duas linhas.
            fonte_nome = _carregar_fonte(max(19, tam_nome - 6), "negrito")
            linhas_nome = _quebrar_texto_duas_linhas(texto_nome, fonte_nome, larg - 24)
        y_nome = cy_foto + raio + 36
        for linha_idx, linha in enumerate(linhas_nome):
            yl = y_nome + linha_idx * (fonte_nome.size + 4)
            desenho.text((cx + 1, yl + 2), linha, font=fonte_nome,
                         fill=cor_nome_sombra, anchor="mm")
            desenho.text((cx, yl), linha, font=fonte_nome,
                         fill=cor_nome, anchor="mm")
        y_info = y_nome + len(linhas_nome) * (fonte_nome.size + 4) + 22
        serviu = int(item.get("serviu") or 0)
        sufixo = "" if serviu == 1 else "s"
        texto_missas = f"{serviu} missa{sufixo} servida{sufixo}"
        fonte_info = _fonte_ajustada_largura(texto_missas, "negrito", 25, 18, larg - 28)
        desenho.text((cx, y_info), texto_missas, font=fonte_info,
                     fill=cor_texto, anchor="mm")
        taxa = float(item.get("taxa_presenca") or 0)
        texto_taxa = f"Assiduidade: {taxa:.1f}%".replace(".", ",")
        fonte_taxa = _fonte_ajustada_largura(texto_taxa, "regular", 22, 16, larg - 28)
        desenho.text((cx, y_info + 34), texto_taxa, font=fonte_taxa,
                     fill=cor_texto, anchor="mm")
        texto_medalha = _medalha_principal_texto(item)
        fonte_medalha = _fonte_ajustada_largura(texto_medalha, "regular", 20, 14, larg - 28)
        desenho.text((cx, y_info + 66), texto_medalha, font=fonte_medalha,
                     fill=cor_ouro_claro if tema_escuro else cor_titulo, anchor="mm")

    # ---- Média geral e demais colocados ----
    total_geral = len(lista)
    media = (
        sum(int(r.get("serviu") or 0) for r in lista) / total_geral
        if total_geral
        else 0.0
    )
    texto_media = (
        f"Média geral: {media:.1f} missas por integrante".replace(".", ",")
        + f" • {total_geral} participante" + ("s" if total_geral != 1 else "")
    )
    fonte_media = _fonte_ajustada_largura(texto_media, "negrito", 27, 18, 940)
    desenho.text((largura / 2, 886), texto_media, font=fonte_media,
                 fill=cor_texto, anchor="mm")
    _desenhar_divisor_destaque(desenho, largura / 2.0, 922, cor_ouro, meia_largura=250)

    restantes = lista[3:10]
    if restantes:
        y = 966
        fonte_linha_nome = _carregar_fonte(25, "negrito")
        fonte_linha_info = _carregar_fonte(22, "regular")
        for posicao, item in enumerate(restantes, start=4):
            nome_item = " ".join(str(item.get("nome") or "").split()) or "—"
            serviu_item = int(item.get("serviu") or 0)
            taxa_item = float(item.get("taxa_presenca") or 0)
            sufixo_item = "" if serviu_item == 1 else "s"
            info = (
                f"{serviu_item} missa{sufixo_item} • "
                f"{taxa_item:.1f}%".replace(".", ",")
            )
            desenho.text((96, y), f"{posicao}º", font=fonte_linha_nome,
                         fill=cor_ouro, anchor="lm")
            nome_ajustado = _fonte_ajustada_largura(nome_item, "negrito", 25, 17, 560)
            desenho.text((158, y), nome_item, font=nome_ajustado,
                         fill=cor_nome, anchor="lm")
            desenho.text((largura - 96, y), info, font=fonte_linha_info,
                         fill=cor_texto, anchor="rm")
            y += 46
    else:
        # Sem outros colocados: mensagem de agradecimento no espaço livre.
        fonte_agradecimento = _carregar_fonte(27, "regular")
        desenho.text(
            (largura / 2, 1030),
            "Parabéns a todos os coroinhas e cerimoniários!",
            font=fonte_agradecimento, fill=cor_texto, anchor="mm",
        )

    # ---- Rodapé ----
    rodape = (
        f"{nome_capela} • Emitido em {date.today().strftime('%d/%m/%Y')}"
    )
    fonte_rodape = _fonte_ajustada_largura(rodape, "regular", 22, 15, 900)
    desenho.text((largura / 2, 1284), rodape, font=fonte_rodape,
                 fill=cor_texto, anchor="mm")

    resultado = imagem.convert("RGB")
    buffer = io.BytesIO()
    resultado.save(buffer, format="PNG", optimize=True)
    return resultado, buffer.getvalue()


# ---------------------------------------------------------------------------
# Álbum de Figurinhas & Passaporte das Missas — ilustrações (Pillow)
# ---------------------------------------------------------------------------

def _gradiente_vertical(
    largura: int,
    altura: int,
    cor_topo: tuple[int, int, int],
    cor_base: tuple[int, int, int],
) -> Image.Image:
    """Gradiente vertical suave (1 px de largura esticado)."""
    coluna = Image.new("RGB", (1, max(1, altura)))
    pixel = coluna.load()
    divisor = max(1, altura - 1)
    for y in range(altura):
        t = y / divisor
        pixel[0, y] = tuple(
            round(a * (1.0 - t) + b * t) for a, b in zip(cor_topo, cor_base)
        )
    return coluna.resize((largura, altura), Image.Resampling.BILINEAR)


def _poligono_espelhado(
    pontos: Sequence[tuple[float, float]], largura: float
) -> list[tuple[float, float]]:
    return [(largura - x, y) for x, y in pontos]


def _estrela_cinco_pontas(
    desenho: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    raio: float,
    cor: tuple[int, int, int],
    alpha: int = 255,
    contorno: tuple[int, int, int] | None = None,
    espessura: int = 2,
) -> None:
    pontos: list[tuple[float, float]] = []
    for i in range(10):
        angulo = -math.pi / 2 + i * math.pi / 5
        r = raio if i % 2 == 0 else raio * 0.44
        pontos.append((cx + r * math.cos(angulo), cy + r * math.sin(angulo)))
    desenho.polygon(pontos, fill=tuple(cor) + (alpha,))
    if contorno is not None:
        desenho.line(pontos + [pontos[0]], fill=tuple(contorno) + (255,), width=espessura)


def _desenhar_coroa_figurinha(
    desenho: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    largura: float,
    cor: tuple[int, int, int],
    gema: tuple[int, int, int],
) -> None:
    base_y = cy
    topo_y = cy - largura * 0.42
    pontos = [
        (cx - largura * 0.5, base_y),
        (cx - largura * 0.56, topo_y),
        (cx - largura * 0.22, base_y - largura * 0.24),
        (cx, topo_y - largura * 0.06),
        (cx + largura * 0.22, base_y - largura * 0.24),
        (cx + largura * 0.56, topo_y),
        (cx + largura * 0.5, base_y),
    ]
    desenho.polygon(pontos, fill=tuple(cor) + (255,), outline=tuple(_misturar_cor(cor, (90, 55, 10), 0.6)) + (255,))
    desenho.rounded_rectangle(
        (cx - largura * 0.52, base_y - largura * 0.06, cx + largura * 0.52, base_y + largura * 0.10),
        radius=largura * 0.05,
        fill=tuple(_misturar_cor(cor, (150, 100, 20), 0.55)) + (255,),
    )
    for dx in (-0.56, 0.0, 0.56):
        r = largura * 0.075
        cy_esfera = topo_y - largura * 0.06 if dx == 0.0 else topo_y + largura * 0.01
        desenho.ellipse(
            (cx + dx * largura - r, cy_esfera - r, cx + dx * largura + r, cy_esfera + r),
            fill=tuple(gema) + (255,),
            outline=tuple(_misturar_cor(cor, (80, 40, 10), 0.5)) + (255,),
            width=2,
        )
    desenho.ellipse(
        (cx - largura * 0.10, base_y - largura * 0.03, cx + largura * 0.10, base_y + largura * 0.11),
        fill=tuple(gema) + (255,),
    )


def _desenhar_rosto_figurinha(
    desenho: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    pele: tuple[int, int, int],
    cor_cabelo: tuple[int, int, int],
    barba: bool,
) -> None:
    contorno = _misturar_cor(pele, (120, 70, 45), 0.62)
    desenho.ellipse(
        (cx - rx, cy - ry, cx + rx, cy + ry),
        fill=tuple(pele) + (255,),
        outline=tuple(contorno) + (255,),
        width=max(2, round(rx * 0.055)),
    )
    olho = _misturar_cor(cor_cabelo, (35, 22, 18), 0.72)
    for lado in (-1, 1):
        ox = cx + lado * rx * 0.36
        oy = cy - ry * 0.06
        desenho.ellipse(
            (ox - rx * 0.095, oy - ry * 0.06, ox + rx * 0.095, oy + ry * 0.06),
            fill=tuple(olho) + (255,),
        )
        desenho.arc(
            (ox - rx * 0.20, oy - ry * 0.24, ox + rx * 0.20, oy + ry * 0.02),
            200, 340, fill=tuple(_misturar_cor(cor_cabelo, (60, 35, 25), 0.7)) + (220,),
            width=max(1, round(rx * 0.045)),
        )
        bochecha = cx + lado * rx * 0.56
        desenho.ellipse(
            (bochecha - rx * 0.14, cy + ry * 0.16, bochecha + rx * 0.14, cy + ry * 0.34),
            fill=(226, 120, 108, 55),
        )
    desenho.line(
        [(cx, cy - ry * 0.02), (cx - rx * 0.06, cy + ry * 0.24), (cx + rx * 0.06, cy + ry * 0.28)],
        fill=tuple(_misturar_cor(pele, (130, 75, 55), 0.55)) + (220,),
        width=max(1, round(rx * 0.045)),
    )
    if barba:
        barba_cor = _misturar_cor(cor_cabelo, (72, 44, 28), 0.78)
        desenho.pieslice(
            (cx - rx * 0.96, cy - ry * 0.08, cx + rx * 0.96, cy + ry * 1.22),
            15, 165, fill=tuple(barba_cor) + (255,),
        )
        desenho.arc(
            (cx - rx * 0.50, cy + ry * 0.42, cx + rx * 0.50, cy + ry * 0.82),
            15, 165, fill=tuple(_misturar_cor(pele, (100, 52, 40), 0.58)) + (255,),
            width=max(2, round(rx * 0.075)),
        )
        desenho.line(
            [(cx - rx * 0.28, cy + ry * 0.42), (cx, cy + ry * 0.34), (cx + rx * 0.28, cy + ry * 0.42)],
            fill=tuple(barba_cor) + (255,),
            width=max(2, round(ry * 0.06)),
        )
    else:
        desenho.arc(
            (cx - rx * 0.34, cy + ry * 0.18, cx + rx * 0.34, cy + ry * 0.62),
            20, 160, fill=(142, 62, 54, 255), width=max(2, round(rx * 0.065)),
        )


def _desenhar_simbolo_figurinha(
    desenho: ImageDraw.ImageDraw,
    U: float,
    simbolo: str,
    cores: dict[str, tuple[int, int, int]],
    figurinha_id: str,
) -> None:
    """Desenha o atributo/emblema devocional da figurinha (em unidades de U)."""
    cx, cy = 0.5 * U, 0.93 * U
    ouro = cores["detalhe"]
    claro = (250, 246, 234)
    escuro = (64, 36, 20)

    def p(x: float, y: float) -> tuple[float, float]:
        return (x * U, y * U)

    if simbolo == "estrela":
        _estrela_cinco_pontas(desenho, 0.79 * U, 0.23 * U, 0.082 * U, (255, 226, 132), 255, (160, 110, 30), max(2, round(U * 0.006)))
        _estrela_cinco_pontas(desenho, 0.20 * U, 0.28 * U, 0.048 * U, (255, 232, 160), 235, None)
        _estrela_cinco_pontas(desenho, 0.84 * U, 0.44 * U, 0.035 * U, (255, 232, 160), 210, None)
        _estrela_cinco_pontas(desenho, 0.50 * U, 0.13 * U, 0.05 * U, (255, 236, 176), 235, None)
    elif simbolo == "escudo":
        pts = [
            p(0.34, 0.78), p(0.66, 0.78), p(0.70, 0.94),
            p(0.62, 1.06), p(0.50, 1.13), p(0.38, 1.06), p(0.30, 0.94),
        ]
        desenho.polygon(pts, fill=claro + (255,), outline=ouro + (255,))
        desenho.line(pts + [pts[0]], fill=ouro + (255,), width=max(3, round(U * 0.014)))
        desenho.line([p(0.50, 0.86), p(0.50, 1.06)], fill=ouro + (255,), width=max(4, round(U * 0.024)))
        desenho.line([p(0.40, 0.93), p(0.60, 0.93)], fill=ouro + (255,), width=max(4, round(U * 0.024)))
        _estrela_cinco_pontas(desenho, 0.50 * U, 0.68 * U, 0.045 * U, (255, 236, 176), 230, None)
    elif simbolo in ("estrelas", "coroa_estrelas"):
        for x, y, r in ((0.20, 0.24, 0.048), (0.80, 0.22, 0.055), (0.14, 0.46, 0.032), (0.86, 0.44, 0.033)):
            _estrela_cinco_pontas(
                desenho, x * U, y * U, r * U, (255, 233, 158), 240, None
            )
    elif simbolo == "hostia":
        if figurinha_id == "sao_carlo_acutis":
            # Notebook aberto com a Hóstia luminosa (São Carlo Acutis).
            desenho.rounded_rectangle(
                (0.30 * U, 0.86 * U, 0.70 * U, 1.05 * U),
                radius=0.025 * U, fill=(58, 72, 96, 255), outline=(210, 218, 230, 255),
                width=max(2, round(U * 0.008)),
            )
            desenho.rectangle(
                (0.335 * U, 0.885 * U, 0.665 * U, 1.015 * U),
                fill=(236, 244, 255, 255),
            )
            desenho.line([p(0.50, 0.885), p(0.50, 1.015)], fill=(150, 168, 190, 255), width=max(1, round(U * 0.006)))
            desenho.line([p(0.365, 0.93), p(0.46, 0.93)], fill=(170, 186, 206, 255), width=max(1, round(U * 0.005)))
            desenho.line([p(0.365, 0.96), p(0.46, 0.96)], fill=(170, 186, 206, 255), width=max(1, round(U * 0.005)))
            desenho.line([p(0.54, 0.93), p(0.635, 0.93)], fill=(170, 186, 206, 255), width=max(1, round(U * 0.005)))
            desenho.line([p(0.54, 0.96), p(0.635, 0.96)], fill=(170, 186, 206, 255), width=max(1, round(U * 0.005)))
            host_x, host_y, raio = 0.50 * U, 0.79 * U, 0.085 * U
        else:
            host_x, host_y, raio = cx, 0.90 * U, 0.105 * U
        for i in range(12):
            ang = i * math.pi / 6
            r0, r1 = raio * 1.08, raio * 1.38
            desenho.line(
                [(host_x + r0 * math.cos(ang), host_y + r0 * math.sin(ang)),
                 (host_x + r1 * math.cos(ang), host_y + r1 * math.sin(ang))],
                fill=ouro + (220,), width=max(2, round(U * 0.007)),
            )
        desenho.ellipse(
            (host_x - raio, host_y - raio, host_x + raio, host_y + raio),
            fill=(255, 252, 242, 255), outline=ouro + (255,),
            width=max(3, round(U * 0.015)),
        )
        desenho.line([(host_x, host_y - raio * 0.55), (host_x, host_y + raio * 0.55)], fill=ouro + (255,), width=max(2, round(U * 0.010)))
        desenho.line([(host_x - raio * 0.42, host_y - raio * 0.08), (host_x + raio * 0.42, host_y - raio * 0.08)], fill=ouro + (255,), width=max(2, round(U * 0.010)))
    elif simbolo == "setas":
        for (x0, y0, x1, y1) in ((0.20, 0.58, 0.78, 0.90), (0.24, 0.98, 0.80, 0.70), (0.30, 1.10, 0.74, 0.58)):
            desenho.line([p(x0, y0), p(x1, y1)], fill=(124, 74, 44, 255), width=max(3, round(U * 0.013)))
            ang = math.atan2(y1 - y0, x1 - x0)
            ponta = 0.065
            a1 = ang + math.pi * 0.82
            a2 = ang - math.pi * 0.82
            desenho.polygon(
                [p(x1, y1),
                 (x1 * U + ponta * U * math.cos(a1), y1 * U + ponta * U * math.sin(a1)),
                 (x1 * U + ponta * U * math.cos(a2), y1 * U + ponta * U * math.sin(a2))],
                fill=ouro + (255,),
            )
    elif simbolo == "rosa":
        desenho.line([p(0.52, 1.12), p(0.56, 0.92), p(0.62, 0.80)], fill=(52, 116, 62, 255), width=max(4, round(U * 0.014)))
        for (x, y, rot) in ((0.47, 0.99, 1), (0.67, 0.96, -1)):
            pts = [p(x, y), p(x - 0.07 * rot, y - 0.045), p(x - 0.09 * rot, y + 0.035)]
            desenho.polygon(pts, fill=(66, 136, 74, 255))
        for (rx, ry, r) in ((0.63, 0.77, 0.062), (0.44, 0.88, 0.045)):
            x, y = rx * U, ry * U
            rr = r * U
            desenho.ellipse((x - rr, y - rr, x + rr, y + rr), fill=(238, 132, 158, 255), outline=(168, 62, 90, 255), width=max(2, round(U * 0.008)))
            desenho.arc((x - rr * 0.7, y - rr * 0.7, x + rr * 0.7, y + rr * 0.7), 30, 300, fill=(255, 214, 226, 255), width=max(2, round(U * 0.009)))
            desenho.ellipse((x - rr * 0.28, y - rr * 0.28, x + rr * 0.28, y + rr * 0.28), fill=(250, 190, 208, 255))
    elif simbolo == "lirio":
        desenho.line([p(0.56, 1.12), p(0.57, 0.90), p(0.59, 0.70)], fill=(52, 116, 62, 255), width=max(4, round(U * 0.013)))
        desenho.polygon([p(0.56, 0.94), p(0.42, 0.86), p(0.50, 1.00)], fill=(66, 136, 74, 255))
        desenho.polygon([p(0.57, 0.98), p(0.71, 0.90), p(0.63, 1.04)], fill=(66, 136, 74, 255))
        for (fx, fy, r) in ((0.59, 0.69, 0.06), (0.45, 0.78, 0.042), (0.70, 0.80, 0.040)):
            x, y = fx * U, fy * U
            rr = r * U
            for ang in (-0.9, 0.0, 0.9):
                px = x + rr * 0.55 * math.sin(ang)
                py = y - rr * 0.55 * math.cos(ang)
                desenho.ellipse((px - rr * 0.36, py - rr * 0.68, px + rr * 0.36, py + rr * 0.68), fill=claro + (255,), outline=(188, 190, 180, 255), width=1)
            desenho.ellipse((x - rr * 0.20, y - rr * 0.08, x + rr * 0.20, y + rr * 0.22), fill=ouro + (255,))
    elif simbolo == "terco":
        for i in range(15):
            t = i / 14
            ang = math.pi * (0.12 + 0.76 * t)
            bx = 0.5 * U + 0.22 * U * math.cos(ang)
            by = 0.57 * U + 0.32 * U * math.sin(ang)
            r = 0.019 * U
            desenho.ellipse((bx - r, by - r, bx + r, by + r), fill=(255, 250, 232, 255), outline=ouro + (255,), width=max(1, round(U * 0.005)))
        desenho.line([p(0.50, 0.87), p(0.50, 0.96)], fill=ouro + (255,), width=max(3, round(U * 0.012)))
        desenho.line([p(0.45, 0.90), p(0.55, 0.90)], fill=ouro + (255,), width=max(3, round(U * 0.012)))
        desenho.ellipse((0.488 * U, 0.94 * U, 0.512 * U, 0.97 * U), fill=ouro + (255,))
    elif simbolo == "medalha":
        desenho.line([p(0.50, 0.64), p(0.50, 0.80)], fill=ouro + (255,), width=max(4, round(U * 0.018)))
        desenho.line([p(0.43, 0.71), p(0.57, 0.71)], fill=ouro + (255,), width=max(4, round(U * 0.018)))
        # Livro aberto (Regra de São Bento)
        desenho.polygon([p(0.28, 0.86), p(0.50, 0.80), p(0.50, 1.06), p(0.28, 1.10)], fill=claro + (255,), outline=ouro + (255,))
        desenho.polygon([p(0.72, 0.86), p(0.50, 0.80), p(0.50, 1.06), p(0.72, 1.10)], fill=(238, 232, 216, 255), outline=ouro + (255,))
        desenho.line([p(0.50, 0.80), p(0.50, 1.06)], fill=ouro + (255,), width=max(2, round(U * 0.008)))
        for yy in (0.91, 0.97):
            desenho.line([p(0.32, yy), p(0.46, yy - 0.01)], fill=(170, 150, 110, 255), width=max(1, round(U * 0.005)))
            desenho.line([p(0.54, yy - 0.01), p(0.68, yy)], fill=(170, 150, 110, 255), width=max(1, round(U * 0.005)))
    elif simbolo == "passaro":
        desenho.line([p(0.28, 1.04), p(0.76, 0.94)], fill=(104, 72, 42, 255), width=max(3, round(U * 0.012)))
        bx, by = 0.66 * U, 0.84 * U
        desenho.ellipse((bx - 0.075 * U, by - 0.060 * U, bx + 0.085 * U, by + 0.065 * U), fill=(202, 162, 110, 255), outline=(112, 74, 42, 255), width=max(2, round(U * 0.006)))
        desenho.ellipse((bx - 0.115 * U, by - 0.090 * U, bx - 0.025 * U, by - 0.005 * U), fill=(214, 176, 122, 255), outline=(112, 74, 42, 255), width=max(2, round(U * 0.006)))
        desenho.polygon([p(0.395, 0.79), p(0.47, 0.83), p(0.395, 0.86)], fill=(226, 142, 62, 255))
        desenho.polygon([p(0.72, 0.85), p(0.86, 0.78), p(0.82, 0.90)], fill=(178, 138, 92, 255))
        desenho.ellipse((bx - 0.090 * U, by - 0.068 * U, bx - 0.072 * U, by - 0.050 * U), fill=(38, 28, 22, 255))
        desenho.arc((bx + 0.005 * U, by - 0.02 * U, bx + 0.09 * U, by + 0.055 * U), 200, 340, fill=(156, 112, 68, 255), width=max(2, round(U * 0.006)))
        _estrela_cinco_pontas(desenho, 0.22 * U, 0.30 * U, 0.04 * U, (255, 236, 170), 220, None)
    elif simbolo == "lampada":
        lx, ly = 0.5 * U, 0.96 * U
        desenho.pieslice((lx - 0.16 * U, ly - 0.08 * U, lx + 0.16 * U, ly + 0.11 * U), 0, 180, fill=ouro + (255,), outline=(140, 98, 28, 255))
        desenho.rounded_rectangle((lx - 0.08 * U, ly - 0.09 * U, lx + 0.08 * U, ly - 0.035 * U), radius=0.02 * U, fill=(240, 200, 102, 255))
        desenho.polygon([(lx + 0.15 * U, ly - 0.02 * U), (lx + 0.25 * U, ly - 0.07 * U), (lx + 0.24 * U, ly + 0.01 * U)], fill=ouro + (255,))
        desenho.arc((lx - 0.25 * U, ly - 0.07 * U, lx - 0.10 * U, ly + 0.11 * U), 90, 270, fill=(150, 104, 34, 255), width=max(3, round(U * 0.013)))
        chama_x, chama_y = lx, ly - 0.19 * U
        desenho.ellipse((chama_x - 0.06 * U, chama_y - 0.02 * U, chama_x + 0.06 * U, chama_y + 0.09 * U), fill=(255, 210, 96, 255))
        desenho.polygon([(chama_x, chama_y - 0.13 * U), (chama_x + 0.05 * U, chama_y + 0.01 * U), (chama_x - 0.05 * U, chama_y + 0.01 * U)], fill=(255, 172, 52, 255))
        for i in range(6):
            ang = -math.pi / 2 + (i - 2.5) * 0.45
            desenho.line([(chama_x, chama_y), (chama_x + 0.20 * U * math.cos(ang), chama_y + 0.20 * U * math.sin(ang))], fill=ouro + (105,), width=max(2, round(U * 0.006)))
    elif simbolo == "raios":
        origem = (0.50 * U, 0.85 * U)
        for i in range(13):
            ang = math.radians(18 + i * 12)
            r0, r1 = 0.12 * U, 0.42 * U
            cor_raio = ouro if i % 2 == 0 else (255, 240, 176)
            desenho.line(
                [(origem[0] + r0 * math.cos(ang), origem[1] + r0 * math.sin(ang)),
                 (origem[0] + r1 * math.cos(ang), origem[1] + r1 * math.sin(ang))],
                fill=cor_raio + (190,), width=max(2, round(U * 0.010)),
            )
        desenho.arc((0.34 * U, 0.62 * U, 0.66 * U, 0.96 * U), 20, 160, fill=ouro + (255,), width=max(2, round(U * 0.008)))
        desenho.ellipse((0.455 * U, 0.93 * U, 0.545 * U, 1.02 * U), fill=(255, 250, 236, 255), outline=ouro + (255,), width=max(2, round(U * 0.008)))
    elif simbolo == "ostensorio":
        ox, oy = 0.5 * U, 0.79 * U
        for i in range(16):
            ang = i * math.pi / 8
            ponta = 0.185 * U if i % 2 == 0 else 0.145 * U
            base = 0.10 * U
            desenho.polygon(
                [(ox + base * math.cos(ang - 0.16), oy + base * math.sin(ang - 0.16)),
                 (ox + base * math.cos(ang + 0.16), oy + base * math.sin(ang + 0.16)),
                 (ox + ponta * math.cos(ang), oy + ponta * math.sin(ang))],
                fill=ouro + (255,),
            )
        desenho.ellipse((ox - 0.105 * U, oy - 0.105 * U, ox + 0.105 * U, oy + 0.105 * U), fill=(255, 248, 224, 255), outline=(150, 104, 30, 255), width=max(3, round(U * 0.012)))
        desenho.ellipse((ox - 0.062 * U, oy - 0.062 * U, ox + 0.062 * U, oy + 0.062 * U), fill=claro + (255,), outline=ouro + (255,), width=max(2, round(U * 0.008)))
        desenho.line([(ox, oy - 0.036 * U), (ox, oy + 0.036 * U)], fill=ouro + (255,), width=max(2, round(U * 0.009)))
        desenho.line([(ox - 0.028 * U, oy - 0.008 * U), (ox + 0.028 * U, oy - 0.008 * U)], fill=ouro + (255,), width=max(2, round(U * 0.009)))
        desenho.rectangle((ox - 0.020 * U, oy + 0.10 * U, ox + 0.020 * U, oy + 0.25 * U), fill=ouro + (255,))
        desenho.polygon([(ox - 0.10 * U, oy + 0.28 * U), (ox + 0.10 * U, oy + 0.28 * U), (ox + 0.05 * U, oy + 0.20 * U), (ox - 0.05 * U, oy + 0.20 * U)], fill=ouro + (255,))
    elif simbolo == "espada":
        desenho.polygon([p(0.34, 1.02), p(0.68, 0.52), p(0.75, 0.58), p(0.42, 1.10)], fill=(232, 238, 248, 255), outline=(110, 126, 150, 255))
        desenho.line([p(0.40, 1.02), p(0.69, 0.59)], fill=(255, 255, 255, 255), width=max(2, round(U * 0.008)))
        desenho.line([p(0.28, 0.94), p(0.50, 1.14)], fill=ouro + (255,), width=max(5, round(U * 0.020)))
        desenho.line([p(0.20, 1.02), p(0.34, 1.16)], fill=(120, 78, 44, 255), width=max(5, round(U * 0.020)))
        desenho.ellipse((0.17 * U, 1.12 * U, 0.27 * U, 1.21 * U), fill=ouro + (255,))
    elif simbolo == "coracao":
        hx, hy = 0.5 * U, 0.91 * U
        rr = 0.095 * U
        coracao = (206, 34, 50, 255)
        desenho.ellipse((hx - rr, hy - rr * 0.85, hx, hy + rr * 0.15), fill=coracao)
        desenho.ellipse((hx, hy - rr * 0.85, hx + rr, hy + rr * 0.15), fill=coracao)
        desenho.polygon([(hx - rr * 0.97, hy - rr * 0.15), (hx + rr * 0.97, hy - rr * 0.15), (hx, hy + rr * 1.15)], fill=coracao)
        desenho.arc((hx - rr * 0.78, hy - rr * 0.62, hx - rr * 0.05, hy + rr * 0.12), 170, 260, fill=(255, 170, 176, 255), width=max(2, round(U * 0.009)))
        desenho.polygon([(hx, hy - rr * 1.05), (hx + rr * 0.34, hy - rr * 1.55), (hx + rr * 0.10, hy - rr * 1.72), (hx + rr * 0.30, hy - rr * 2.10), (hx, hy - rr * 1.85), (hx - rr * 0.30, hy - rr * 2.10), (hx - rr * 0.10, hy - rr * 1.72), (hx - rr * 0.34, hy - rr * 1.55)], fill=(255, 190, 76, 255), outline=(212, 126, 30, 255))
        desenho.line([(hx, hy - rr * 1.95), (hx, hy - rr * 1.10)], fill=ouro + (255,), width=max(2, round(U * 0.010)))
        desenho.line([(hx - rr * 0.26, hy - rr * 1.63), (hx + rr * 0.26, hy - rr * 1.63)], fill=ouro + (255,), width=max(2, round(U * 0.010)))
        for i in range(7):
            ang = math.radians(35 + i * 18)
            desenho.line([(hx + rr * 1.15 * math.cos(ang), hy + rr * 0.6 * math.sin(ang)), (hx + rr * 1.55 * math.cos(ang), hy + rr * 0.95 * math.sin(ang))], fill=(255, 224, 132, 180), width=max(2, round(U * 0.007)))
    elif simbolo == "coroa":
        desenho.line([p(0.76, 0.62), p(0.76, 1.05)], fill=ouro + (255,), width=max(5, round(U * 0.020)))
        desenho.line([p(0.70, 0.74), p(0.82, 0.74)], fill=ouro + (255,), width=max(5, round(U * 0.020)))
        desenho.ellipse((0.72 * U, 0.55 * U, 0.80 * U, 0.63 * U), fill=ouro + (255,), outline=(140, 96, 28, 255), width=2)
        desenho.line([p(0.76, 0.55), p(0.76, 0.46)], fill=ouro + (255,), width=max(3, round(U * 0.014)))
        desenho.line([p(0.72, 0.49), p(0.80, 0.49)], fill=ouro + (255,), width=max(3, round(U * 0.014)))


@lru_cache(maxsize=64)
def _imagem_arte_figurinha(numero: int, lado: int) -> Image.Image:
    """Carrega e redimensiona a arte sacra oficial da figurinha (com cache)."""
    caminho = album.caminho_imagem(numero)
    with Image.open(caminho) as original:
        arte = original.convert("RGB")
    lado = max(32, int(lado))
    if arte.size != (lado, lado):
        arte = arte.resize((lado, lado), Image.Resampling.LANCZOS)
    return arte


def _renderizar_figurinha_base(numero: int, largura: int) -> Image.Image:
    """Monta a estampa colorida em 2x com a arte sacra oficial e devolve no tamanho pedido."""
    dados = album.figurinha_por_numero(numero)
    cores = dados["cores"]
    L = max(80, int(largura))
    U = float(L * 2)
    W = int(round(U))
    H = int(round(U * 1.4))
    imagem = _gradiente_vertical(
        W, H, cores["fundo2"], cores["fundo"]
    ).convert("RGBA")
    desenho = ImageDraw.Draw(imagem, "RGBA")

    # Raios de luz suaves atr?s da moldura (d?o brilho ? carta).
    centro = (0.5 * U, 0.50 * U)
    for i in range(24):
        ang = 2 * math.pi * i / 24
        a = ang - 0.048
        b = ang + 0.048
        r = 0.95 * U
        desenho.polygon(
            [
                centro,
                (centro[0] + r * math.cos(a), centro[1] + r * math.sin(a)),
                (centro[0] + r * math.cos(b), centro[1] + r * math.sin(b)),
            ],
            fill=(255, 238, 180, 16 if i % 2 == 0 else 8),
        )

    # Moldura externa ornamentada (dourada e com cantos arredondados).
    margem = 0.022 * U
    desenho.rounded_rectangle(
        (margem, margem, U - margem, 1.4 * U - margem),
        radius=0.085 * U,
        outline=tuple(cores["detalhe"]) + (255,),
        width=max(4, round(U * 0.014)),
    )
    desenho.rounded_rectangle(
        (margem + 0.020 * U, margem + 0.020 * U,
         U - margem - 0.020 * U, 1.4 * U - margem - 0.020 * U),
        radius=0.065 * U,
        outline=(255, 244, 208, 150),
        width=max(2, round(U * 0.005)),
    )

    # Arte sacra oficial (quadrada) com moldura dourada e sombra suave.
    lado_arte = 0.886 * U
    arte_x = (U - lado_arte) / 2.0
    arte_y = 0.058 * U
    lado_px = max(32, int(round(lado_arte)))
    raio_arte = max(6, round(0.032 * U))
    arte = _imagem_arte_figurinha(numero, lado_px)

    sombra = Image.new("RGBA", (lado_px + 16, lado_px + 16), (0, 0, 0, 0))
    ImageDraw.Draw(sombra).rounded_rectangle(
        (5, 6, lado_px + 10, lado_px + 11),
        radius=raio_arte,
        fill=(24, 12, 6, 140),
    )
    sombra = sombra.filter(ImageFilter.GaussianBlur(max(2, round(U * 0.010))))
    _colar_rgba(
        imagem, sombra,
        int(round(arte_x)) - 8, int(round(arte_y)) - 8,
    )

    arte_rgba = arte.convert("RGBA")
    mascara_arte = Image.new("L", (lado_px, lado_px), 0)
    ImageDraw.Draw(mascara_arte).rounded_rectangle(
        (0, 0, lado_px - 1, lado_px - 1), radius=raio_arte, fill=255
    )
    arte_rgba.putalpha(mascara_arte)
    _colar_rgba(
        imagem, arte_rgba,
        int(round(arte_x)), int(round(arte_y)),
    )
    desenho.rounded_rectangle(
        (arte_x, arte_y, arte_x + lado_arte, arte_y + lado_arte),
        radius=raio_arte,
        outline=(255, 238, 184, 235),
        width=max(3, round(U * 0.010)),
    )
    desenho.rounded_rectangle(
        (arte_x + 0.010 * U, arte_y + 0.010 * U,
         arte_x + lado_arte - 0.010 * U, arte_y + lado_arte - 0.010 * U),
        radius=max(4, raio_arte - round(0.008 * U)),
        outline=tuple(cores["detalhe"]) + (190,),
        width=max(2, round(U * 0.005)),
    )

    # Placa com o nome do santo (bord? escuro e filete dourado).
    topo_faixa = 0.972 * U
    base_faixa = 1.350 * U
    desenho.rounded_rectangle(
        (0.060 * U, topo_faixa, 0.940 * U, base_faixa),
        radius=0.045 * U,
        fill=tuple(_misturar_cor(cores["fundo2"], (12, 8, 8), 0.80)) + (242,),
        outline=tuple(cores["detalhe"]) + (255,),
        width=max(3, round(U * 0.010)),
    )
    desenho.line(
        [(0.095 * U, topo_faixa + 0.026 * U), (0.905 * U, topo_faixa + 0.026 * U)],
        fill=(255, 240, 196, 105),
        width=max(1, round(U * 0.004)),
    )
    titulo = str(dados["nome_curto"])
    largura_texto = 0.80 * U
    tamanho = max(12, round(0.102 * U))
    linhas: list[str] = []
    fonte_titulo = _carregar_fonte(tamanho, "titulo")
    while tamanho > max(10, round(0.056 * U)):
        fonte_titulo = _carregar_fonte(tamanho, "titulo")
        linhas = _quebrar_por_palavras(titulo, largura_texto, lambda t: fonte_titulo.getlength(t))
        if len(linhas) <= 2 and all(fonte_titulo.getlength(linha) <= largura_texto for linha in linhas):
            break
        tamanho -= 1
    if not linhas:
        linhas = [titulo]
    if len(linhas) > 2:
        linhas = linhas[:2]
        linhas[1] = linhas[1].rstrip(".") + "?"
    altura_linha = tamanho * 1.14
    total_texto = altura_linha * len(linhas)
    base_texto = (topo_faixa + base_faixa) / 2.0
    primeira_y = base_texto - total_texto / 2.0 + altura_linha / 2.0
    for i, linha in enumerate(linhas):
        yy = primeira_y + i * altura_linha
        desenho.text(
            (U / 2 + max(1, round(U * 0.003)), yy + max(1, round(U * 0.003))),
            linha, font=fonte_titulo, fill=(24, 10, 8, 190), anchor="mm",
        )
        desenho.text(
            (U / 2, yy), linha, font=fonte_titulo,
            fill=(255, 248, 226, 255), anchor="mm",
        )

    # N?mero da figurinha no medalh?o dourado do canto superior esquerdo.
    num_cx, num_cy, num_r = 0.128 * U, 0.138 * U, 0.074 * U
    desenho.ellipse(
        (num_cx - num_r, num_cy - num_r, num_cx + num_r, num_cy + num_r),
        fill=tuple(cores["detalhe"]) + (255,),
        outline=(255, 248, 224, 255),
        width=max(3, round(U * 0.010)),
    )
    desenho.ellipse(
        (num_cx - num_r * 0.80, num_cy - num_r * 0.80,
         num_cx + num_r * 0.80, num_cy + num_r * 0.80),
        outline=(255, 246, 212, 180), width=max(1, round(U * 0.004)),
    )
    fonte_num = _carregar_fonte(max(10, round(0.094 * U)), "negrito")
    desenho.text(
        (num_cx, num_cy + 0.003 * U), str(int(dados["numero"])),
        font=fonte_num, fill=(64, 30, 12, 255), anchor="mm",
    )

    # Pequena cruz ornamental no canto superior direito.
    cruz_x, cruz_y, cruz_r = 0.882 * U, 0.118 * U, 0.028 * U
    desenho.line(
        [(cruz_x, cruz_y - cruz_r), (cruz_x, cruz_y + cruz_r)],
        fill=(255, 244, 208, 235), width=max(2, round(U * 0.009)),
    )
    desenho.line(
        [(cruz_x - cruz_r * 0.72, cruz_y - cruz_r * 0.18),
         (cruz_x + cruz_r * 0.72, cruz_y - cruz_r * 0.18)],
        fill=(255, 244, 208, 235), width=max(2, round(U * 0.009)),
    )

    # M?scara de cantos arredondados da carta.
    mascara = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mascara).rounded_rectangle(
        (0, 0, W - 1, H - 1), radius=0.080 * U, fill=255
    )
    imagem.putalpha(mascara)
    return imagem.resize((L, round(L * 1.4)), Image.Resampling.LANCZOS)


@lru_cache(maxsize=256)
def _figurinha_album_cache(
    numero: int, desbloqueada: bool, texto_falta: str, largura: int
) -> Image.Image:
    imagem = _renderizar_figurinha_base(numero, largura).copy()
    if desbloqueada:
        return imagem
    # Estado bloqueado: tons de sépia apagados + selo discreto com o que falta.
    rgb = imagem.convert("RGB")
    cinza = ImageOps.grayscale(rgb)
    sepia = ImageOps.colorize(cinza, black=(34, 26, 20), white=(214, 202, 180))
    sepia = Image.blend(sepia, Image.new("RGB", sepia.size, (56, 44, 34)), 0.22)
    bloqueada = sepia.convert("RGBA")
    bloqueada.putalpha(imagem.getchannel("A"))
    desenho = ImageDraw.Draw(bloqueada, "RGBA")
    U = float(largura * 2) / 2.0  # medidas no tamanho final
    selo_texto = (texto_falta or "Figurinha bloqueada").strip()
    tamanho_fonte = max(9, round(0.060 * U))
    largura_max = 0.70 * U
    linhas: list[str] = []
    while tamanho_fonte > 8:
        fonte_selo = _carregar_fonte(tamanho_fonte, "negrito")
        linhas = _quebrar_por_palavras(selo_texto, largura_max, lambda t: fonte_selo.getlength(t))
        if len(linhas) <= 2:
            break
        tamanho_fonte -= 1
    if not linhas:
        linhas = [selo_texto]
    if len(linhas) > 2:
        linhas = linhas[:2]
    altura_linha = tamanho_fonte * 1.18
    largura_texto = max(fonte_selo.getlength(linha) for linha in linhas)
    largura_selo = min(0.82 * U, max(0.32 * U, largura_texto + 0.10 * U))
    altura_selo = len(linhas) * altura_linha + 0.085 * U
    selo_cx, selo_cy = 0.5 * U, 0.90 * U
    x0 = selo_cx - largura_selo / 2.0
    x1 = selo_cx + largura_selo / 2.0
    y0 = selo_cy - altura_selo / 2.0
    y1 = selo_cy + altura_selo / 2.0
    desenho.rounded_rectangle(
        (x0, y0, x1, y1), radius=altura_selo * 0.32,
        fill=(34, 24, 18, 226), outline=(214, 178, 108, 220),
        width=max(2, round(U * 0.008)),
    )
    for i, linha in enumerate(linhas):
        yy = selo_cy - (len(linhas) - 1) * altura_linha / 2.0 + i * altura_linha
        desenho.text((selo_cx, yy), linha, font=fonte_selo, fill=(246, 232, 200, 255), anchor="mm")
    # Cadeado discreto acima do selo.
    lock_cy = y0 - 0.070 * U
    lock_r = 0.032 * U
    desenho.arc(
        (selo_cx - lock_r * 0.62, lock_cy - lock_r * 1.30, selo_cx + lock_r * 0.62, lock_cy + lock_r * 0.10),
        180, 360, fill=(236, 208, 148, 230), width=max(3, round(U * 0.012)),
    )
    desenho.rounded_rectangle(
        (selo_cx - lock_r, lock_cy - lock_r * 0.20, selo_cx + lock_r, lock_cy + lock_r * 0.95),
        radius=lock_r * 0.28, fill=(224, 194, 132, 235),
    )
    desenho.ellipse(
        (selo_cx - lock_r * 0.16, lock_cy + lock_r * 0.18, selo_cx + lock_r * 0.16, lock_cy + lock_r * 0.50),
        fill=(54, 38, 24, 255),
    )
    # Diminui levemente a saturação geral do selo/número para o estado bloqueado.
    return bloqueada


def gerar_figurinha_album(
    figurinha: Any,
    desbloqueada: bool | None = None,
    texto_falta: str | None = None,
    largura: int = 300,
) -> Image.Image:
    """Gera a carta ilustrada de uma figurinha (1 a 20) para tela/álbum/PDF.

    ``figurinha`` pode ser o número (1–20) ou um dicionário da coleção (como os
    devolvidos por ``album_figurinhas.avaliar_figurinhas``). Quando o dicionário
    já traz ``desbloqueada`` e ``texto_falta``, eles são usados por padrão.
    Retorna uma ``PIL.Image`` RGBA em formato retrato (largura × 1,4×largura).
    """
    if isinstance(figurinha, dict):
        numero = int(figurinha.get("numero", 0))
        if desbloqueada is None:
            desbloqueada = bool(figurinha.get("desbloqueada", True))
        if texto_falta is None:
            texto_falta = str(figurinha.get("texto_falta", "") or "")
    else:
        numero = int(figurinha)
        if desbloqueada is None:
            desbloqueada = True
    album.figurinha_por_numero(numero)  # valida 1..20
    texto = str(texto_falta or "")
    if desbloqueada:
        texto = ""
    return _figurinha_album_cache(
        numero, bool(desbloqueada), texto, max(80, int(largura))
    ).copy()


@lru_cache(maxsize=256)
def _figurinha_album_png_cache(
    numero: int, desbloqueada: bool, texto_falta: str, largura: int
) -> bytes:
    imagem = _figurinha_album_cache(
        numero, desbloqueada, texto_falta if not desbloqueada else "", largura
    )
    buffer = io.BytesIO()
    imagem.save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()


def gerar_figurinha_album_png(
    figurinha: Any,
    desbloqueada: bool | None = None,
    texto_falta: str | None = None,
    largura: int = 300,
) -> bytes:
    """Versão em bytes PNG de :func:`gerar_figurinha_album` (com cache)."""
    if isinstance(figurinha, dict):
        numero = int(figurinha.get("numero", 0))
        if desbloqueada is None:
            desbloqueada = bool(figurinha.get("desbloqueada", True))
        if texto_falta is None:
            texto_falta = str(figurinha.get("texto_falta", "") or "")
    else:
        numero = int(figurinha)
        if desbloqueada is None:
            desbloqueada = True
    album.figurinha_por_numero(numero)
    texto = "" if desbloqueada else str(texto_falta or "")
    return _figurinha_album_png_cache(
        numero, bool(desbloqueada), texto, max(80, int(largura))
    )


def _fundo_album_retrato() -> Image.Image:
    """Fundo claro e elegante (marfim/dourado) para a imagem do álbum."""
    largura, altura = 1080, 1350
    imagem = _gradiente_vertical(largura, altura, (255, 251, 240), (242, 226, 194)).convert("RGBA")
    # Brilho suave no topo.
    luz = Image.new("RGBA", (largura, altura), (0, 0, 0, 0))
    dl = ImageDraw.Draw(luz)
    for i in range(6):
        r = 520 - i * 70
        dl.ellipse((largura / 2 - r, -r * 0.72, largura / 2 + r, r * 0.72), fill=(255, 255, 255, 18))
    imagem = Image.alpha_composite(imagem, luz.filter(ImageFilter.GaussianBlur(26)))
    # Ornamentos de canto discretos.
    desenho = ImageDraw.Draw(imagem, "RGBA")
    ouro = (188, 146, 74, 210)
    for (cx, cy, sx, sy) in ((28, 28, 1, 1), (largura - 28, 28, -1, 1), (28, altura - 28, 1, -1), (largura - 28, altura - 28, -1, -1)):
        desenho.line([(cx, cy + sy * 54), (cx, cy), (cx + sx * 54, cy)], fill=ouro, width=4)
        desenho.line([(cx + sx * 10, cy + sy * 42), (cx + sx * 10, cy + sy * 10), (cx + sx * 42, cy + sy * 10)], fill=(188, 146, 74, 130), width=2)
        r = 8
        desenho.polygon([(cx + sx * 76, cy - r), (cx + sx * 84, cy), (cx + sx * 76, cy + r), (cx + sx * 68, cy)], fill=(188, 146, 74, 190))
    desenho.rounded_rectangle((20, 20, largura - 20, altura - 20), radius=28, outline=(188, 146, 74, 150), width=3)
    desenho.rounded_rectangle((31, 31, largura - 31, altura - 31), radius=22, outline=(188, 146, 74, 75), width=1)
    return imagem


def gerar_imagem_album(
    nome: str,
    metricas: Mapping[str, Any] | None = None,
    status: Sequence[Mapping[str, Any]] | None = None,
    capela: str = "Capela São Sebastião",
) -> tuple[Image.Image, bytes]:
    """Gera a imagem 1080x1350 (retrato) do Álbum de Figurinhas para WhatsApp.

    Mostra a barra de progresso e as 20 figurinhas em grade **5 colunas × 4
    linhas** (estampas coloridas quando desbloqueadas e em sépia com o selo do
    que falta quando bloqueadas). Recebe ``metricas`` (dict do ranking) ou
    ``status`` já avaliado por ``album_figurinhas.avaliar_figurinhas``.
    Retorna ``(imagem_pil, bytes_png)``.
    """
    if status is None:
        avaliadas = album.avaliar_figurinhas(metricas or {})
    else:
        avaliadas = [dict(item) for item in status]
        if len(avaliadas) != album.TOTAL_FIGURINHAS:
            avaliadas = album.avaliar_figurinhas(metricas or {})
    desbloqueadas = sum(1 for item in avaliadas if item.get("desbloqueada"))
    total = album.TOTAL_FIGURINHAS
    nome_limpo = _limpar_espacos(nome) or "Coroinha"
    capela_limpa = _limpar_espacos(capela) or "Capela São Sebastião"

    largura, altura = 1080, 1350
    imagem = _fundo_album_retrato()
    desenho = ImageDraw.Draw(imagem, "RGBA")

    # Cabeçalho.
    cor_bordo = (96, 26, 44, 255)
    cor_ouro = (190, 148, 74, 255)
    cor_ouro_claro = (246, 220, 158, 255)
    cor_marfim = (255, 250, 236, 255)
    cabecalho = f"PASTORAL DOS COROINHAS • {capela_limpa.upper()}"
    tam_cab = 21
    fonte_cab = _carregar_fonte(tam_cab, "negrito")
    while tam_cab > 12 and _largura_espacada(cabecalho, fonte_cab, 1.5) > 980:
        tam_cab -= 1
        fonte_cab = _carregar_fonte(tam_cab, "negrito")
    _desenhar_texto_espacado(desenho, largura / 2, 46, cabecalho, fonte_cab, cor_bordo, 1.5)

    titulo = "ÁLBUM DE FIGURINHAS"
    fonte_titulo = _carregar_fonte(46, "titulo")
    desenho.text((largura / 2 + 2, 86 + 2), titulo, font=fonte_titulo, fill=(214, 186, 130, 120), anchor="mm")
    desenho.text((largura / 2, 86), titulo, font=fonte_titulo, fill=cor_bordo, anchor="mm")
    _desenhar_divisor_destaque(desenho, largura / 2, 116, cor_ouro, 190)

    # Nome do coroinha.
    fonte_nome = _fonte_ajustada_largura(nome_limpo.upper(), "negrito", 32, 18, 960)
    desenho.text((largura / 2, 148), nome_limpo.upper(), font=fonte_nome, fill=(74, 42, 28, 255), anchor="mm")

    # Barra de progresso.
    texto_progresso = f"{desbloqueadas} de {total} figurinhas conquistadas"
    fonte_prog = _carregar_fonte(24, "negrito")
    desenho.text((largura / 2, 182), texto_progresso, font=fonte_prog, fill=(116, 66, 36, 255), anchor="mm")
    barra_x0, barra_x1, barra_y, barra_h = 190, largura - 190, 199, 16
    desenho.rounded_rectangle((barra_x0, barra_y, barra_x1, barra_y + barra_h), radius=8, fill=(232, 214, 182, 255), outline=(190, 148, 74, 190), width=2)
    if desbloqueadas > 0:
        preenchida = max(barra_h, round((barra_x1 - barra_x0) * desbloqueadas / total))
        desenho.rounded_rectangle((barra_x0, barra_y, barra_x0 + preenchida, barra_y + barra_h), radius=8, fill=(190, 148, 74, 255))

    # Grade 5 colunas × 4 linhas (20 estampas), dimensionada para caber
    # entre o cabeçalho (y≈222) e o rodapé (y≈1300).
    topo_grade = 224
    base_grade = 1286
    gap_x, gap_y = 12, 10
    altura_celula = (base_grade - topo_grade - 3 * gap_y) / 4.0
    largura_fig = int(round(altura_celula / 1.4))
    altura_fig = int(round(largura_fig * 1.4))
    largura_celula = float(largura_fig)
    largura_grade = 5 * largura_fig + 4 * gap_x
    margem_lateral = (largura - largura_grade) / 2.0
    for indice, item in enumerate(avaliadas[:total]):
        linha, coluna = divmod(indice, 5)
        x = int(round(margem_lateral + coluna * (largura_celula + gap_x)))
        y = int(round(topo_grade + linha * (altura_fig + gap_y)))
        figurinha_img = gerar_figurinha_album(
            item,
            desbloqueada=bool(item.get("desbloqueada")),
            texto_falta=str(item.get("texto_falta", "")),
            largura=largura_fig,
        )
        # Sombra discreta atrás de cada estampa.
        sombra = Image.new("RGBA", (largura_fig + 10, altura_fig + 10), (0, 0, 0, 0))
        ImageDraw.Draw(sombra).rounded_rectangle((4, 5, largura_fig + 4, altura_fig + 5), radius=12, fill=(64, 40, 16, 70))
        sombra = sombra.filter(ImageFilter.GaussianBlur(4))
        _colar_rgba(imagem, sombra, x - 5, y - 5)
        _colar_rgba(imagem, figurinha_img, x, y)

    # Rodapé.
    rodape = "Continue servindo com alegria e fidelidade ao altar!"
    fonte_rodape = _fonte_ajustada_largura(rodape, "regular", 25, 16, 960)
    desenho.text((largura / 2, 1318), rodape, font=fonte_rodape, fill=(116, 66, 36, 255), anchor="mm")

    rgb = imagem.convert("RGB")
    buffer = io.BytesIO()
    rgb.save(buffer, format="PNG", optimize=True)
    return rgb, buffer.getvalue()
