# -*- coding: utf-8 -*-
"""Álbum de Figurinhas & Passaporte das Missas da Pastoral dos Coroinhas.

Módulo sem dependências de Streamlit, Pillow ou ReportLab: contém a coleção
oficial das **20 figurinhas** (Jesus, Nossa Senhora e Santos) com seus títulos,
descrições, cores temáticas e regras de desbloqueio, além das funções que
avaliam o progresso de cada coroinha/cerimoniário.

As regras combinam as métricas já calculadas pelo ranking:
``serviu`` (missas servidas), ``substituicoes`` (substituições feitas),
``reunioes_presentes`` (reuniões/ensaios) e ``pontos_quiz`` (Quiz dos
Coroinhas). A 20ª figurinha (Jesus Cristo Rei) é liberada quando as 19
anteriores estiverem conquistadas.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping, Sequence

TOTAL_FIGURINHAS = 20
COLUNAS_ALBUM = 5
LINHAS_ALBUM = 4

# Pasta com as 20 artes sacras oficiais das figurinhas (800×800, JPG).
IMAGENS_DIR = Path(__file__).resolve().parent / "album_imagens"

# Cada figurinha tem um tipo de critério e uma meta. A nº 20 é especial:
# depende de todas as anteriores (``tipo="todas_anteriores"``).
FIGURINHAS: tuple[dict[str, Any], ...] = (
    {
        "numero": 1,
        "id": "menino_jesus",
        "titulo": "Menino Jesus",
        "nome_curto": "Menino Jesus",
        "descricao": "Deus menino, luz que nasce no altar.",
        "criterio": "1+ missa servida",
        "tipo": "serviu",
        "meta": 1,
        "figura": "menino",
        "simbolo": "estrela",
        "veu": False,
        "barba": False,
        "coroa": False,
        "cores": {
            "fundo": (30, 72, 138),
            "fundo2": (12, 34, 78),
            "manto": (182, 40, 52),
            "tunica": (252, 244, 224),
            "detalhe": (242, 198, 92),
            "pele": (244, 206, 170),
        },
    },
    {
        "numero": 2,
        "id": "anjo_da_guarda",
        "titulo": "Anjo da Guarda",
        "nome_curto": "Anjo da Guarda",
        "descricao": "Companheiro fiel que guarda cada passo.",
        "criterio": "1+ substituição feita",
        "tipo": "substituicoes",
        "meta": 1,
        "figura": "anjo",
        "simbolo": "escudo",
        "veu": False,
        "barba": False,
        "coroa": False,
        "cores": {
            "fundo": (70, 110, 170),
            "fundo2": (28, 52, 104),
            "manto": (245, 242, 230),
            "tunica": (235, 228, 208),
            "detalhe": (238, 196, 92),
            "pele": (244, 206, 170),
        },
    },
    {
        "numero": 3,
        "id": "nossa_senhora_aparecida",
        "titulo": "Nossa Senhora Aparecida",
        "nome_curto": "N. Sra. Aparecida",
        "descricao": "Padroeira do Brasil, mãe que acolhe.",
        "criterio": "2+ missas servidas",
        "tipo": "serviu",
        "meta": 2,
        "figura": "maria",
        "simbolo": "estrelas",
        "veu": True,
        "barba": False,
        "coroa": True,
        "cores": {
            "fundo": (22, 58, 128),
            "fundo2": (10, 28, 72),
            "manto": (38, 74, 158),
            "tunica": (248, 246, 238),
            "detalhe": (240, 196, 80),
            "pele": (238, 192, 152),
        },
    },
    {
        "numero": 4,
        "id": "sao_tarcisio",
        "titulo": "São Tarcísio",
        "nome_curto": "São Tarcísio",
        "descricao": "Padroeiro dos coroinhas, fiel ao altar.",
        "criterio": "3+ missas servidas",
        "tipo": "serviu",
        "meta": 3,
        "figura": "jovem",
        "simbolo": "hostia",
        "veu": False,
        "barba": False,
        "coroa": False,
        "cores": {
            "fundo": (120, 30, 48),
            "fundo2": (62, 10, 24),
            "manto": (168, 24, 42),
            "tunica": (252, 248, 240),
            "detalhe": (236, 190, 84),
            "pele": (242, 202, 166),
        },
    },
    {
        "numero": 5,
        "id": "sao_sebastiao",
        "titulo": "São Sebastião",
        "nome_curto": "São Sebastião",
        "descricao": "Padroeiro da capela, coragem e fidelidade.",
        "criterio": "4+ missas servidas",
        "tipo": "serviu",
        "meta": 4,
        "figura": "jovem",
        "simbolo": "setas",
        "veu": False,
        "barba": False,
        "coroa": False,
        "cores": {
            "fundo": (132, 26, 34),
            "fundo2": (64, 10, 18),
            "manto": (168, 30, 40),
            "tunica": (246, 238, 214),
            "detalhe": (238, 196, 92),
            "pele": (240, 200, 166),
        },
    },
    {
        "numero": 6,
        "id": "santa_teresinha",
        "titulo": "Santa Teresinha",
        "nome_curto": "Santa Teresinha",
        "descricao": "Pequena via de amor e confiança.",
        "criterio": "5+ missas servidas",
        "tipo": "serviu",
        "meta": 5,
        "figura": "freira",
        "simbolo": "rosa",
        "veu": True,
        "barba": False,
        "coroa": False,
        "cores": {
            "fundo": (92, 62, 104),
            "fundo2": (46, 26, 64),
            "manto": (118, 80, 60),
            "tunica": (126, 86, 64),
            "detalhe": (244, 196, 206),
            "pele": (244, 208, 178),
        },
    },
    {
        "numero": 7,
        "id": "sao_jose",
        "titulo": "São José",
        "nome_curto": "São José",
        "descricao": "Pai adotivo de Jesus, silêncio e serviço.",
        "criterio": "1+ reunião/ensaio",
        "tipo": "reunioes_presentes",
        "meta": 1,
        "figura": "santo",
        "simbolo": "lirio",
        "veu": False,
        "barba": True,
        "coroa": False,
        "cores": {
            "fundo": (38, 86, 92),
            "fundo2": (16, 44, 56),
            "manto": (64, 108, 96),
            "tunica": (236, 218, 184),
            "detalhe": (238, 196, 92),
            "pele": (232, 188, 150),
        },
    },
    {
        "numero": 8,
        "id": "nossa_senhora_fatima",
        "titulo": "Nossa Senhora de Fátima",
        "nome_curto": "N. Sra. de Fátima",
        "descricao": "Mãe que pede oração e paz.",
        "criterio": "6+ missas servidas",
        "tipo": "serviu",
        "meta": 6,
        "figura": "maria",
        "simbolo": "terco",
        "veu": True,
        "barba": False,
        "coroa": True,
        "cores": {
            "fundo": (42, 86, 150),
            "fundo2": (18, 44, 94),
            "manto": (230, 236, 246),
            "tunica": (250, 250, 248),
            "detalhe": (238, 196, 92),
            "pele": (242, 204, 170),
        },
    },
    {
        "numero": 9,
        "id": "sao_bento",
        "titulo": "São Bento",
        "nome_curto": "São Bento",
        "descricao": "Ora et labora: fé e compromisso.",
        "criterio": "7+ missas servidas",
        "tipo": "serviu",
        "meta": 7,
        "figura": "santo",
        "simbolo": "medalha",
        "veu": False,
        "barba": True,
        "coroa": False,
        "cores": {
            "fundo": (48, 46, 56),
            "fundo2": (20, 18, 26),
            "manto": (34, 32, 40),
            "tunica": (228, 222, 210),
            "detalhe": (232, 196, 104),
            "pele": (238, 196, 158),
        },
    },
    {
        "numero": 10,
        "id": "sao_francisco_de_assis",
        "titulo": "São Francisco de Assis",
        "nome_curto": "São Francisco",
        "descricao": "Alegria, simplicidade e amor à criação.",
        "criterio": "8+ missas servidas",
        "tipo": "serviu",
        "meta": 8,
        "figura": "santo",
        "simbolo": "passaro",
        "veu": False,
        "barba": True,
        "coroa": False,
        "cores": {
            "fundo": (64, 104, 62),
            "fundo2": (28, 54, 34),
            "manto": (112, 78, 48),
            "tunica": (128, 92, 58),
            "detalhe": (236, 190, 88),
            "pele": (236, 192, 154),
        },
    },
    {
        "numero": 11,
        "id": "santa_luzia",
        "titulo": "Santa Luzia",
        "nome_curto": "Santa Luzia",
        "descricao": "Luz que ilumina os caminhos.",
        "criterio": "5+ pontos no quiz",
        "tipo": "pontos_quiz",
        "meta": 5,
        "figura": "santo",
        "simbolo": "lampada",
        "veu": False,
        "barba": False,
        "coroa": False,
        "cores": {
            "fundo": (120, 34, 54),
            "fundo2": (58, 12, 30),
            "manto": (158, 34, 52),
            "tunica": (240, 226, 196),
            "detalhe": (246, 200, 96),
            "pele": (242, 202, 166),
        },
    },
    {
        "numero": 12,
        "id": "santo_antonio",
        "titulo": "Santo Antônio",
        "nome_curto": "Santo Antônio",
        "descricao": "Intercessor das coisas perdidas e da caridade.",
        "criterio": "10+ missas servidas",
        "tipo": "serviu",
        "meta": 10,
        "figura": "santo",
        "simbolo": "lirio",
        "veu": False,
        "barba": True,
        "coroa": False,
        "cores": {
            "fundo": (80, 92, 52),
            "fundo2": (36, 46, 24),
            "manto": (112, 78, 48),
            "tunica": (126, 92, 58),
            "detalhe": (240, 198, 96),
            "pele": (236, 192, 154),
        },
    },
    {
        "numero": 13,
        "id": "nossa_senhora_das_gracas",
        "titulo": "Nossa Senhora das Graças",
        "nome_curto": "N. Sra. das Graças",
        "descricao": "Mãe das graças, cheia de luz.",
        "criterio": "12+ missas servidas",
        "tipo": "serviu",
        "meta": 12,
        "figura": "maria",
        "simbolo": "raios",
        "veu": True,
        "barba": False,
        "coroa": True,
        "cores": {
            "fundo": (40, 68, 148),
            "fundo2": (18, 34, 88),
            "manto": (238, 244, 252),
            "tunica": (250, 250, 250),
            "detalhe": (244, 204, 102),
            "pele": (242, 204, 170),
        },
    },
    {
        "numero": 14,
        "id": "sao_domingos_savio",
        "titulo": "São Domingos Sávio",
        "nome_curto": "São Domingos",
        "descricao": "Jovem santo, exemplo de pureza e alegria.",
        "criterio": "2+ reuniões/ensaios",
        "tipo": "reunioes_presentes",
        "meta": 2,
        "figura": "jovem",
        "simbolo": "lirio",
        "veu": False,
        "barba": False,
        "coroa": False,
        "cores": {
            "fundo": (52, 104, 150),
            "fundo2": (22, 50, 88),
            "manto": (62, 92, 152),
            "tunica": (244, 240, 228),
            "detalhe": (240, 196, 92),
            "pele": (244, 206, 170),
        },
    },
    {
        "numero": 15,
        "id": "sao_carlo_acutis",
        "titulo": "São Carlo Acutis",
        "nome_curto": "São Carlo Acutis",
        "descricao": "Padroeiro da internet, fé e amizade.",
        "criterio": "10+ pontos no quiz",
        "tipo": "pontos_quiz",
        "meta": 10,
        "figura": "jovem",
        "simbolo": "hostia",
        "veu": False,
        "barba": False,
        "coroa": False,
        "cores": {
            "fundo": (46, 96, 142),
            "fundo2": (18, 44, 82),
            "manto": (116, 154, 200),
            "tunica": (242, 242, 240),
            "detalhe": (242, 198, 96),
            "pele": (242, 204, 172),
        },
    },
    {
        "numero": 16,
        "id": "santa_clara_de_assis",
        "titulo": "Santa Clara de Assis",
        "nome_curto": "Santa Clara",
        "descricao": "Pobreza feliz e amor à Eucaristia.",
        "criterio": "15+ missas servidas",
        "tipo": "serviu",
        "meta": 15,
        "figura": "freira",
        "simbolo": "ostensorio",
        "veu": True,
        "barba": False,
        "coroa": False,
        "cores": {
            "fundo": (110, 86, 60),
            "fundo2": (54, 38, 26),
            "manto": (112, 80, 52),
            "tunica": (128, 94, 62),
            "detalhe": (244, 206, 112),
            "pele": (242, 202, 168),
        },
    },
    {
        "numero": 17,
        "id": "sao_miguel_arcanjo",
        "titulo": "São Miguel Arcanjo",
        "nome_curto": "São Miguel",
        "descricao": "Defensor da fé, força e coragem.",
        "criterio": "3+ substituições feitas",
        "tipo": "substituicoes",
        "meta": 3,
        "figura": "anjo",
        "simbolo": "espada",
        "veu": False,
        "barba": False,
        "coroa": False,
        "cores": {
            "fundo": (72, 78, 120),
            "fundo2": (28, 30, 62),
            "manto": (190, 196, 220),
            "tunica": (228, 230, 240),
            "detalhe": (242, 198, 90),
            "pele": (240, 204, 170),
        },
    },
    {
        "numero": 18,
        "id": "nossa_senhora_auxiliadora",
        "titulo": "Nossa Senhora Auxiliadora",
        "nome_curto": "N. Sra. Auxiliadora",
        "descricao": "Auxílio seguro nas alegrias e lutas.",
        "criterio": "18+ missas servidas",
        "tipo": "serviu",
        "meta": 18,
        "figura": "maria",
        "simbolo": "coroa_estrelas",
        "veu": True,
        "barba": False,
        "coroa": True,
        "cores": {
            "fundo": (26, 70, 140),
            "fundo2": (10, 32, 80),
            "manto": (44, 86, 172),
            "tunica": (250, 246, 236),
            "detalhe": (244, 200, 86),
            "pele": (242, 204, 170),
        },
    },
    {
        "numero": 19,
        "id": "sagrado_coracao_de_jesus",
        "titulo": "Sagrado Coração de Jesus",
        "nome_curto": "Sagrado Coração",
        "descricao": "Coração que ama sem medida.",
        "criterio": "20+ missas servidas",
        "tipo": "serviu",
        "meta": 20,
        "figura": "jesus",
        "simbolo": "coracao",
        "veu": False,
        "barba": True,
        "coroa": False,
        "cores": {
            "fundo": (112, 26, 42),
            "fundo2": (54, 8, 20),
            "manto": (164, 30, 44),
            "tunica": (250, 242, 228),
            "detalhe": (244, 202, 104),
            "pele": (242, 204, 170),
        },
    },
    {
        "numero": 20,
        "id": "jesus_cristo_rei",
        "titulo": "Jesus Cristo Rei",
        "nome_curto": "Jesus Cristo Rei",
        "descricao": "Rei do universo, Senhor da vida.",
        "criterio": "Todas as 19 figurinhas anteriores",
        "tipo": "todas_anteriores",
        "meta": 19,
        "figura": "jesus",
        "simbolo": "coroa",
        "veu": False,
        "barba": True,
        "coroa": True,
        "cores": {
            "fundo": (118, 78, 20),
            "fundo2": (56, 32, 8),
            "manto": (150, 28, 36),
            "tunica": (252, 244, 220),
            "detalhe": (250, 212, 110),
            "pele": (242, 204, 170),
        },
    },
)

FIGURINHAS_POR_NUMERO: dict[int, dict[str, Any]] = {
    int(figurinha["numero"]): figurinha for figurinha in FIGURINHAS
}
FIGURINHAS_POR_ID: dict[str, dict[str, Any]] = {
    str(figurinha["id"]): figurinha for figurinha in FIGURINHAS
}

_METRICAS_PADRAO: dict[str, str] = {
    "serviu": "missa",
    "substituicoes": "substituição",
    "reunioes_presentes": "reunião/ensaio",
    "pontos_quiz": "ponto no quiz",
}
_PLURAL_METRICAS: dict[str, str] = {
    "serviu": "missas",
    "substituicoes": "substituições",
    "reunioes_presentes": "reuniões/ensaios",
    "pontos_quiz": "pontos no quiz",
}


def _inteiro_nao_negativo(valor: Any) -> int:
    try:
        return max(0, int(valor or 0))
    except (TypeError, ValueError):
        return 0


def normalizar_metricas(metricas: Any) -> dict[str, int]:
    """Normaliza as métricas do coroinha/cerimoniário para as 4 chaves usadas.

    Aceita tanto um dicionário (item do ranking ou do cadastro) quanto um
    objeto com atributos. Valores ausentes ou inválidos viram ``0``.
    """
    if metricas is None:
        dados: Mapping[str, Any] = {}
    elif isinstance(metricas, Mapping):
        dados = metricas
    else:
        dados = {
            chave: getattr(metricas, chave, 0)
            for chave in ("serviu", "presentes", "substituicoes",
                          "reunioes_presentes", "pontos_quiz")
        }
    substitutos = _inteiro_nao_negativo(
        dados.get("substituicoes", dados.get("substituicoes_feitas", 0))
    )
    serviu = _inteiro_nao_negativo(dados.get("serviu", 0))
    if not serviu:
        presentes = _inteiro_nao_negativo(dados.get("presentes", 0))
        serviu = presentes + substitutos
    return {
        "serviu": serviu,
        "substituicoes": substitutos,
        "reunioes_presentes": _inteiro_nao_negativo(
            dados.get("reunioes_presentes", dados.get("reunioes", 0))
        ),
        "pontos_quiz": _inteiro_nao_negativo(
            dados.get("pontos_quiz", dados.get("pontos", 0))
        ),
    }


def _texto_falta(tipo: str, faltante: int) -> str:
    if faltante <= 0:
        return ""
    if faltante == 1:
        return f"Falta {faltante} {_METRICAS_PADRAO[tipo]}"
    return f"Faltam {faltante} {_PLURAL_METRICAS[tipo]}"


def avaliar_figurinhas(metricas: Any) -> list[dict[str, Any]]:
    """Avalia as 20 figurinhas e devolve uma lista com o status de cada uma.

    Cada item é uma cópia dos dados da figurinha acrescida de:
    - ``desbloqueada`` (bool);
    - ``valor`` (progresso atual na regra);
    - ``meta`` (valor necessário);
    - ``progresso`` (0 a 100);
    - ``texto_falta`` (texto amigável quando bloqueada, ex.: "Faltam 2 missas");
    - ``criterio_curto`` (ex.: "1+ missa servida").
    """
    dados = normalizar_metricas(metricas)
    resultado: list[dict[str, Any]] = []
    anteriores_desbloqueadas = 0
    for base in FIGURINHAS:
        figurinha = dict(base)
        tipo = str(figurinha["tipo"])
        meta = int(figurinha["meta"])
        if tipo == "todas_anteriores":
            valor = anteriores_desbloqueadas
            desbloqueada = anteriores_desbloqueadas >= meta
            if desbloqueada:
                texto_falta = ""
            else:
                faltam = max(1, meta - anteriores_desbloqueadas)
                texto_falta = (
                    f"Falta {faltam} figurinha anterior"
                    if faltam == 1
                    else f"Faltam {faltam} figurinhas anteriores"
                )
        else:
            valor = dados.get(tipo, 0)
            desbloqueada = valor >= meta
            texto_falta = "" if desbloqueada else _texto_falta(
                tipo, meta - valor
            )
        figurinha.update(
            {
                "desbloqueada": bool(desbloqueada),
                "valor": int(valor),
                "meta": meta,
                "progresso": (
                    100
                    if desbloqueada
                    else int(round(min(100, (valor / meta) * 100))) if meta else 0
                ),
                "texto_falta": texto_falta,
                "criterio_curto": (
                    "Todas as 19 anteriores"
                    if tipo == "todas_anteriores"
                    else str(base["criterio"])
                ),
            }
        )
        resultado.append(figurinha)
        if desbloqueada:
            anteriores_desbloqueadas += 1
    return resultado


def resumo_album(metricas: Any) -> dict[str, Any]:
    """Resumo do álbum: total, conquistadas, faltantes e percentual."""
    avaliadas = avaliar_figurinhas(metricas)
    desbloqueadas = sum(1 for item in avaliadas if item["desbloqueada"])
    return {
        "total": TOTAL_FIGURINHAS,
        "desbloqueadas": desbloqueadas,
        "faltam": TOTAL_FIGURINHAS - desbloqueadas,
        "percentual": round(desbloqueadas / TOTAL_FIGURINHAS * 100, 1),
        "figurinhas": avaliadas,
    }


def proxima_figurinha(avaliadas: Sequence[Mapping[str, Any]]) -> dict[str, Any] | None:
    """Retorna a primeira figurinha ainda bloqueada (ou ``None`` se completo)."""
    for item in avaliadas:
        if not item.get("desbloqueada"):
            return dict(item)
    return None


def figurinha_por_numero(numero: Any) -> dict[str, Any]:
    """Devolve os dados-base da figurinha pelo número (1 a 20)."""
    try:
        chave = int(numero)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Número de figurinha inválido: {numero!r}") from exc
    if chave not in FIGURINHAS_POR_NUMERO:
        raise ValueError(
            f"Número de figurinha inválido: {numero!r}. Use 1 a {TOTAL_FIGURINHAS}."
        )
    return dict(FIGURINHAS_POR_NUMERO[chave])


def nome_arquivo_imagem(figurinha: Any) -> str:
    """Nome do arquivo da arte sacra oficial (ex.: ``01_menino_jesus.jpg``)."""
    if isinstance(figurinha, Mapping):
        numero_base = figurinha.get("numero")
    else:
        numero_base = figurinha
    dados = figurinha_por_numero(numero_base)
    return f"{int(dados['numero']):02d}_{dados['id']}.jpg"


def caminho_imagem(figurinha: Any) -> Path:
    """Caminho completo da arte sacra oficial da figurinha em ``album_imagens/``."""
    return IMAGENS_DIR / nome_arquivo_imagem(figurinha)


def montar_mensagem_album(
    nome: str, metricas: Any, *, capela: str = "Capela São Sebastião"
) -> str:
    """Mensagem pronta para parabenizar o coroinha pelo álbum conquistado."""
    resumo = resumo_album(metricas)
    nome_limpo = str(nome or "Coroinha").strip() or "Coroinha"
    conquistadas = resumo["desbloqueadas"]
    total = resumo["total"]
    linhas = [
        f"📒 *ÁLBUM DE FIGURINHAS — {nome_limpo.upper()}*",
        f"_{capela}_",
        "",
        f"🌟 {conquistadas} de {total} figurinhas conquistadas!",
    ]
    if conquistadas == total:
        linhas.append(
            "Que alegria! O álbum está completo, com Jesus, Nossa Senhora e "
            "tantos santos acompanhando sua caminhada no altar. 🙏"
        )
    else:
        falta_txt = (
            f"Falta {resumo['faltam']} figurinha"
            if resumo["faltam"] == 1
            else f"Faltam {resumo['faltam']} figurinhas"
        )
        linhas.append(
            f"{falta_txt} para completar a coleção. Continue servindo com "
            "alegria e fidelidade! ✨"
        )
    return "\n".join(linhas)
