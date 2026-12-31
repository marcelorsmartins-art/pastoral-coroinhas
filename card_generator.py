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
from typing import Any, Callable, Iterable, Sequence

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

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


def nome_curto_escala(valor: Any) -> str:
    """Reduz o nome para exibição na escala: primeiro nome + segundo nome.

    Exemplos: ``"Alana Camile Soares"`` → ``"Alana Camile"``;
    ``"Amanda Maria Nuscitelli Gaça"`` → ``"Amanda Maria"``;
    ``"Gabriele Moreira Santos da Silva"`` → ``"Gabriele Moreira"``.
    Nomes com até duas palavras são mantidos como estão; quando o segundo
    nome é uma partícula (``"José da Silva"`` ou ``"Maria das Graças"``), ela
    é mantida junto com o nome seguinte. Usado apenas na exibição (card,
    WhatsApp e PDF mensal); o banco continua guardando o nome completo.
    """
    texto = " ".join(str(valor or "").split())
    if not texto:
        return ""
    palavras = texto.split(" ")
    if len(palavras) <= 2:
        return texto
    selecionadas = [palavras[0]]
    indice = 1
    if palavras[indice].lower() in _PARTICULAS_NOME:
        while (
            indice < len(palavras)
            and palavras[indice].lower() in _PARTICULAS_NOME
        ):
            selecionadas.append(palavras[indice])
            indice += 1
        if indice >= len(palavras):
            return texto
        selecionadas.append(palavras[indice])
    else:
        selecionadas.append(palavras[indice])
    return " ".join(selecionadas)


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

    if data_fmt and dia_semana:
        inicio = f"{data_fmt} - {dia_semana}"
    else:
        inicio = data_fmt or dia_semana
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

    mapa: dict[str, list[str]] = {}
    for chave, valor in funcoes_brutas.items():
        if chave is None:
            continue
        # Compatibilidade: escalas antigas são reconhecidas pelo nome atual.
        chave_norm = _normalizar_chave(nome_funcao_exibicao(chave))
        mapa.setdefault(chave_norm, []).extend(
            nome_curto_escala(nome) for nome in _normalizar_nomes(valor)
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
    return _ConteudoCard(cabecalho=cabecalho, responsaveis=responsaveis, funcoes=funcoes_card)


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

        texto_nome = nome_curto_escala(item["nome"]) or "Coroinha"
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
        linhas.append("")
        linhas.append("✨ *Destaques do mês:*")
        for item in itens:
            linhas.append(
                f"• {nome_curto_escala(item['nome'])} — {item['categoria']}"
            )
    linhas.extend(["", FRASE_DESTAQUE_MES])
    return "\n".join(linhas)
