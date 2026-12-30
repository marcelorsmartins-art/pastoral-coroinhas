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
