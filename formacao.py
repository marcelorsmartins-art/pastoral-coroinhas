# -*- coding: utf-8 -*-
"""Conteúdo de formação litúrgica para os coroinhas.

Módulo sem dependências de Streamlit: guarda o **Guia de Formação Litúrgica**
completo, organizado em 6 categorias (utensílios da Eucaristia, objetos de
incensação/purificação/ritos, vestes e paramentos, mobiliário/livros/espaços,
partes da Santa Missa e gestos do coroinha, e cores litúrgicas).
"""

from __future__ import annotations

import unicodedata
from pathlib import Path
from typing import Any

# Pasta com as 33 fotos (600×400) dos objetos, utensílios, vestes e espaços.
IMAGENS_GUIA_DIR = Path(__file__).resolve().parent / "guia_imagens"

from quiz_data import (
    NIVEL_FORMACAO,
    NIVEL_INICIANTE,
    NIVEL_VETERANOS,
    NIVEIS_QUIZ,
    PERGUNTAS,
)

# Reexporta o banco do Quiz também por ``formacao`` (além de ``quiz_data`` e
# ``quiz``), garantindo que ``formacao.PERGUNTAS`` tenha as 82 perguntas.
PERGUNTAS_QUIZ = PERGUNTAS

__all__ = [
    "CATEGORIAS_GUIA",
    "CORES_LITURGICAS",
    "MOBILIARIO_LIVROS",
    "NIVEIS_QUIZ",
    "NIVEL_FORMACAO",
    "NIVEL_INICIANTE",
    "NIVEL_VETERANOS",
    "IMAGENS_GUIA_DIR",
    "OBJETOS_LITURGICOS",
    "OBJETOS_RITOS",
    "PARTES_SANTA_MISSA",
    "PERGUNTAS",
    "PERGUNTAS_QUIZ",
    "UTENSILIOS_EUCARISTIA",
    "VESTES_LITURGICAS",
    "cor_por_nome",
    "item_do_guia",
    "objeto_por_nome",
]

# ---------------------------------------------------------------------------
# 1. Utensílios para a Eucaristia (9 itens)
# ---------------------------------------------------------------------------
UTENSILIOS_EUCARISTIA: tuple[dict[str, str], ...] = (
    {
        "nome": "Cálice",
        "icone": "🍷",
        "imagem": "calice.jpg",
        "descricao": (
            "Recipiente sagrado onde o vinho é colocado para ser consagrado no "
            "Sangue de Cristo."
        ),
    },
    {
        "nome": "Patena",
        "icone": "🟡",
        "imagem": "patena.jpg",
        "descricao": (
            "Pequeno prato dourado onde se coloca a hóstia grande do sacerdote, "
            "simbolizando o Corpo de Cristo."
        ),
    },
    {
        "nome": "Âmbula",
        "icone": "🥣",
        "imagem": "ambula.jpg",
        "descricao": (
            "Vaso sagrado usado para conter e distribuir as hóstias consagradas "
            "aos fiéis."
        ),
    },
    {
        "nome": "Cibório",
        "icone": "🏺",
        "imagem": "ciborio.jpg",
        "descricao": (
            "Vaso sagrado com tampa e cruz no topo, usado para guardar a "
            "Eucaristia dentro do Sacrário."
        ),
    },
    {
        "nome": "Teca",
        "icone": "💼",
        "imagem": "teca.jpg",
        "descricao": (
            "Pequeno estojo metálico usado pelos ministros ou sacerdotes para "
            "levar a Eucaristia aos enfermos."
        ),
    },
    {
        "nome": "Hóstia",
        "icone": "🍞",
        "imagem": "hostia.jpg",
        "descricao": (
            "Pão ázimo (sem fermento) que se torna o Corpo de Cristo na "
            "consagração (hóstia magna para o sacerdote e partículas para os "
            "fiéis)."
        ),
    },
    {
        "nome": "Galhetas",
        "icone": "🍶",
        "imagem": "galhetas.jpg",
        "descricao": (
            "Dois pequenos jarros (geralmente de vidro) com água e vinho "
            "apresentados no ofertório."
        ),
    },
    {
        "nome": "Corporal, Sanguíneo e Pala",
        "icone": "🧻",
        "imagem": "corporal_sanguineo_pala.jpg",
        "descricao": (
            "Os panos e o cartão quadrado de linho branco que protegem e "
            "purificam o Corpo e o Sangue de Cristo sobre o altar. O Corporal "
            "é o pano quadrado estendido no centro do altar; o Sanguíneo enxuga "
            "o cálice e os lábios do sacerdote; a Pala cobre a abertura do cálice."
        ),
    },
    {
        "nome": "Ostensório (Custódia)",
        "icone": "☀️",
        "imagem": "ostensorio.jpg",
        "descricao": (
            "Peça solene em forma de sol usada para expor o Santíssimo "
            "Sacramento à adoração dos fiéis."
        ),
    },
)

# ---------------------------------------------------------------------------
# 2. Objetos de Incensação, Purificação e Ritos (8 itens)
# ---------------------------------------------------------------------------
OBJETOS_RITOS: tuple[dict[str, str], ...] = (
    {
        "nome": "Turíbulo",
        "icone": "🔥",
        "imagem": "turibulo.jpg",
        "descricao": (
            "Incensário de metal suspenso por correntes, simbolizando a oração "
            "dos fiéis que sobe a Deus."
        ),
    },
    {
        "nome": "Naveta",
        "icone": "⛵",
        "imagem": "naveta.jpg",
        "descricao": (
            "Pequeno vaso em forma de barco que guarda o incenso em grãos antes "
            "de ser colocado no turíbulo."
        ),
    },
    {
        "nome": "Lavabo",
        "icone": "🚰",
        "imagem": "lavabo.jpg",
        "descricao": (
            "Conjunto de bacia e jarro usado junto com o Manustérgio (toalhinha) "
            "para o sacerdote lavar e enxugar as mãos no ofertório."
        ),
    },
    {
        "nome": "Caldeirinha e Asperges",
        "icone": "💧",
        "imagem": "caldeirinha.jpg",
        "descricao": (
            "Recipiente portátil de água benta e o instrumento usado para "
            "aspergir o povo e os objetos."
        ),
    },
    {
        "nome": "Sineta / Carrilhão",
        "icone": "🔔",
        "imagem": "sineta.jpg",
        "descricao": (
            "Tocada pelo coroinha nos momentos solenes da Consagração para chamar "
            "a atenção da assembleia."
        ),
    },
    {
        "nome": "Crucifixo / Cruz Processional",
        "icone": "✝️",
        "imagem": "crucifixo.jpg",
        "descricao": (
            "Presente sobre o altar e levada à frente das procissões, lembrando o "
            "sacrifício de Cristo."
        ),
    },
    {
        "nome": "Velas e Castiçais",
        "icone": "🕯️",
        "imagem": "velas.jpg",
        "descricao": (
            "Usadas no altar e nas procissões, simbolizando Cristo como a Luz do "
            "Mundo."
        ),
    },
    {
        "nome": "Vasos dos Santos Óleos",
        "icone": "🫙",
        "imagem": "santos_oleos.jpg",
        "descricao": (
            "Recipientes que guardam o Óleo dos Catecúmenos, o Óleo dos Enfermos "
            "e o Santo Crisma."
        ),
    },
)

# ---------------------------------------------------------------------------
# 3. Vestes Litúrgicas e Paramentos (7 itens)
# ---------------------------------------------------------------------------
VESTES_LITURGICAS: tuple[dict[str, str], ...] = (
    {
        "nome": "Alva ou Túnica",
        "icone": "👕",
        "imagem": "alva.jpg",
        "descricao": (
            "Veste longa branca ou neutra usada pelos ministros e coroinhas, "
            "lembrando a pureza do Batismo."
        ),
    },
    {
        "nome": "Batina e Sobrepeliz",
        "icone": "🧥",
        "imagem": "batina.jpg",
        "descricao": (
            "Traje tradicional dos coroinhas (batina vermelha ou preta por baixo "
            "e sobrepeliz branca por cima)."
        ),
    },
    {
        "nome": "Amito",
        "icone": "🧣",
        "imagem": "amito.jpg",
        "descricao": (
            "Pano branco colocado ao redor do pescoço e ombros antes de vestir a "
            "alva."
        ),
    },
    {
        "nome": "Cíngulo",
        "icone": "🪢",
        "imagem": "cingulo.jpg",
        "descricao": "Cordão que ajusta a túnica/alva na cintura.",
    },
    {
        "nome": "Estola",
        "icone": "🎗️",
        "imagem": "estola.jpg",
        "descricao": (
            "Faixa usada sobre os ombros pelos ministros ordenados (bispos, "
            "padres e diáconos), simbolizando autoridade e serviço."
        ),
    },
    {
        "nome": "Casula",
        "icone": "👘",
        "imagem": "casula.jpg",
        "descricao": (
            "Manto solene usado pelo sacerdote que preside a Missa, acompanhando "
            "a cor litúrgica do dia."
        ),
    },
    {
        "nome": "Dalmática",
        "icone": "🥋",
        "imagem": "dalmatica.jpg",
        "descricao": "Veste própria do diácono nas celebrações solenes.",
    },
)

# ---------------------------------------------------------------------------
# 4. Mobiliário, Livros e Espaços da Igreja (9 itens)
# ---------------------------------------------------------------------------
MOBILIARIO_LIVROS: tuple[dict[str, str], ...] = (
    {
        "nome": "Altar e Pedra D'Ara",
        "icone": "⛪",
        "imagem": "altar.jpg",
        "descricao": (
            "Mesa central do sacrifício eucarístico (a Pedra D'Ara é a pedra "
            "sagrada no centro do altar onde se guardam relíquias de mártires)."
        ),
    },
    {
        "nome": "Credência",
        "icone": "🪑",
        "imagem": "credencia.jpg",
        "descricao": (
            "Mesinha lateral onde ficam preparados os objetos que serão levados "
            "ao altar."
        ),
    },
    {
        "nome": "Ambão",
        "icone": "📖",
        "imagem": "ambao.jpg",
        "descricao": (
            "Mesa da Palavra, de onde são proclamadas as leituras, o Salmo e o "
            "Evangelho."
        ),
    },
    {
        "nome": "Lecionário",
        "icone": "📚",
        "imagem": "lecionario.jpg",
        "descricao": (
            "Livro que contém as leituras bíblicas, salmos e evangelhos usados no "
            "ambão (Semanal, Dominical e Santoral)."
        ),
    },
    {
        "nome": "Evangeliário",
        "slug": "evangeliario",
        "icone": "✝️",
        "imagem": "evangeliario.jpg",
        "descricao": (
            "Livro sagrado e ornamentado que contém apenas os Evangelhos "
            "proclamados na Santa Missa. É levado em destaque na procissão de "
            "entrada pelo diácono ou leitor, colocado sobre o altar e levado ao "
            "ambão para a proclamação do Evangelho."
        ),
    },
    {
        "nome": "Missal Romano",
        "icone": "📕",
        "imagem": "missal.jpg",
        "descricao": (
            "Livro grande com as orações próprias do sacerdote no altar."
        ),
    },
    {
        "nome": "Sacrário (Tabernáculo)",
        "icone": "🔒",
        "imagem": "sacrario.jpg",
        "descricao": "Local digno e seguro onde fica guardada a Eucaristia.",
    },
    {
        "nome": "Faldistório",
        "icone": "💺",
        "imagem": "faldistorio.jpg",
        "descricao": (
            "Assento especial sem encosto usado pelo bispo em celebrações "
            "pontificais."
        ),
    },
    {
        "nome": "Presbitério e Sacristia",
        "icone": "🏰",
        "imagem": "presbiterio.jpg",
        "descricao": (
            "O espaço elevado ao redor do altar e a sala onde os ministros e "
            "coroinhas se preparam."
        ),
    },
)

# ---------------------------------------------------------------------------
# 5. Partes da Santa Missa e Gestos do Coroinha
# ---------------------------------------------------------------------------
PARTES_SANTA_MISSA: tuple[dict[str, str], ...] = (
    {
        "nome": "Ritos Iniciais",
        "icone": "🙏",
        "quando": "1ª etapa",
        "descricao": (
            "Canto de entrada, saudação, ato penitencial, Glória (quando "
            "prescrito) e oração coletora. O coroinha participa da procissão de "
            "entrada, ajuda a acomodar o Missal no altar e acompanha os gestos "
            "de reverência."
        ),
    },
    {
        "nome": "Liturgia da Palavra",
        "icone": "📖",
        "quando": "2ª etapa",
        "descricao": (
            "Primeira leitura, Salmo responsorial, Segunda leitura (quando há), "
            "Evangelho, homilia, Credo e Oração dos Fiéis. O coroinha acompanha "
            "a proclamação com atenção, leva o Missal ou o Lecionário ao ambão "
            "quando solicitado e mantém a reverência."
        ),
    },
    {
        "nome": "Ofertório",
        "icone": "🍞",
        "quando": "3ª etapa",
        "descricao": (
            "Apresentação do pão e do vinho, lavagem das mãos e oração sobre as "
            "oferendas. O coroinha leva as Galhetas, o Lavabo e o Manustérgio, "
            "ajuda a preparar o altar e apresenta o cálice e a patena ao "
            "sacerdote."
        ),
    },
    {
        "nome": "Consagração",
        "icone": "✨",
        "quando": "4ª etapa",
        "descricao": (
            "O sacerdote pronuncia as palavras da consagração: o pão se torna o "
            "Corpo de Cristo e o vinho, o Sangue de Cristo. O coroinha "
            "ajoelha-se em silêncio, toca a Sineta nos momentos previstos e "
            "acompanha o rito com reverência."
        ),
    },
    {
        "nome": "Comunhão",
        "icone": "🤍",
        "quando": "5ª etapa",
        "descricao": (
            "Pai-Nosso, Rito da Paz, fração do Pão e distribuição da Eucaristia. "
            "O coroinha colabora com o Rito da Paz, auxilia na organização da "
            "fila ou nos vasos sagrados quando solicitado e retorna ao lugar com "
            "respeito."
        ),
    },
    {
        "nome": "Ritos Finais",
        "icone": "🔔",
        "quando": "6ª etapa",
        "descricao": (
            "Bênção final, despedida ('Ite, missa est') e procissão de saída. O "
            "coroinha acompanha a procissão, ajuda a organizar os objetos na "
            "credência e na sacristia e faz reverência ao altar antes de sair."
        ),
    },
)

# ---------------------------------------------------------------------------
# 6. Cores Litúrgicas (6 cores)
# ---------------------------------------------------------------------------
CORES_LITURGICAS: tuple[dict[str, str], ...] = (
    {
        "nome": "Verde",
        "icone": "🌿",
        "cor_hex": "#2e7d32",
        "quando": "Tempo Comum",
        "descricao": (
            "Usada na maior parte do ano, nos domingos e dias úteis do Tempo "
            "Comum. Representa a esperança e o crescimento na fé."
        ),
    },
    {
        "nome": "Roxo",
        "icone": "🟣",
        "cor_hex": "#6a3d9a",
        "quando": "Advento e Quaresma",
        "descricao": (
            "Tempo de preparação e conversão. Também pode ser usada nas "
            "celebrações dos fiéis defuntos."
        ),
    },
    {
        "nome": "Branco/Dourado",
        "icone": "✨",
        "cor_hex": "#f4e3ae",
        "quando": "Natal, Páscoa e festas",
        "descricao": (
            "Usada no Natal, na Páscoa e nas festas de Nosso Senhor, de Nossa "
            "Senhora e dos santos que não são mártires. O dourado pode substituir "
            "o branco."
        ),
    },
    {
        "nome": "Vermelho",
        "icone": "🔴",
        "cor_hex": "#b3261e",
        "quando": "Paixão, Pentecostes e mártires",
        "descricao": (
            "Usada no Domingo de Ramos, na Sexta-feira Santa, no Pentecostes e "
            "nas festas dos mártires e do Espírito Santo."
        ),
    },
    {
        "nome": "Rosa",
        "icone": "🌸",
        "cor_hex": "#e58fb0",
        "quando": "Gaudete e Laetare",
        "descricao": (
            "Usada apenas dois dias no ano: no 3º domingo do Advento (Gaudete) e "
            "no 4º domingo da Quaresma (Laetare), como sinal de alegria no meio "
            "da espera."
        ),
    },
    {
        "nome": "Preto",
        "icone": "🖤",
        "cor_hex": "#1c1c1c",
        "quando": "Sexta-feira Santa e exéquias",
        "descricao": (
            "Usada na Sexta-feira Santa (Paixão do Senhor) e nas missas de "
            "exéquias e sufrágio pelos fiéis defuntos, expressando luto e "
            "esperança na ressurreição. Pode ser substituída pelo roxo."
        ),
    },
)

# ---------------------------------------------------------------------------
# Categorias do Guia de Formação Litúrgica
# ---------------------------------------------------------------------------
CATEGORIAS_GUIA: tuple[dict[str, Any], ...] = (
    {
        "id": "utensilios_eucaristia",
        "titulo": "Utensílios para a Eucaristia",
        "icone": "🍷",
        "icone_secao": "cup-hot",
        "itens": UTENSILIOS_EUCARISTIA,
    },
    {
        "id": "objetos_ritos",
        "titulo": "Objetos de Incensação, Purificação e Ritos",
        "icone": "🔥",
        "icone_secao": "fire",
        "itens": OBJETOS_RITOS,
    },
    {
        "id": "vestes",
        "titulo": "Vestes Litúrgicas e Paramentos",
        "icone": "🧥",
        "icone_secao": "person-standing",
        "itens": VESTES_LITURGICAS,
    },
    {
        "id": "mobiliario_livros",
        "titulo": "Mobiliário, Livros e Espaços da Igreja",
        "icone": "⛪",
        "icone_secao": "building",
        "itens": MOBILIARIO_LIVROS,
    },
    {
        "id": "partes_missa",
        "titulo": "Partes da Santa Missa e Gestos do Coroinha",
        "icone": "🙏",
        "icone_secao": "list-ol",
        "itens": PARTES_SANTA_MISSA,
    },
    {
        "id": "cores",
        "titulo": "Cores Litúrgicas",
        "icone": "🎨",
        "icone_secao": "palette",
        "itens": CORES_LITURGICAS,
    },
)

# Lista plana dos objetos litúrgicos (categorias 1 a 4) para buscas e testes.
OBJETOS_LITURGICOS: tuple[dict[str, str], ...] = tuple(
    item
    for categoria in CATEGORIAS_GUIA[:4]
    for item in categoria["itens"]
)

# Termos alternativos aceitos pela busca por nome.
_ALIASES_OBJETOS: dict[str, str] = {
    "manustergio": "Lavabo",
    "manusterio": "Lavabo",
    "corporal": "Corporal, Sanguíneo e Pala",
    "sanguineo": "Corporal, Sanguíneo e Pala",
    "sanguinho": "Corporal, Sanguíneo e Pala",
    "pala": "Corporal, Sanguíneo e Pala",
    "missal": "Missal Romano",
    "sacrario": "Sacrário (Tabernáculo)",
    "tabernaculo": "Sacrário (Tabernáculo)",
    "ostensorio": "Ostensório (Custódia)",
    "custodia": "Ostensório (Custódia)",
    "crucifixo": "Crucifixo / Cruz Processional",
    "cruz processional": "Crucifixo / Cruz Processional",
    "sineta": "Sineta / Carrilhão",
    "carrilhao": "Sineta / Carrilhão",
    "altar": "Altar e Pedra D'Ara",
    "pedra d'ara": "Altar e Pedra D'Ara",
    "pedra d ara": "Altar e Pedra D'Ara",
    "presbiterio": "Presbitério e Sacristia",
    "sacristia": "Presbitério e Sacristia",
    "caldeirinha": "Caldeirinha e Asperges",
    "asperges": "Caldeirinha e Asperges",
    "velas": "Velas e Castiçais",
    "casticais": "Velas e Castiçais",
    "batina": "Batina e Sobrepeliz",
    "sobrepeliz": "Batina e Sobrepeliz",
    "alva": "Alva ou Túnica",
    "tunica": "Alva ou Túnica",
}

_ALIASES_CORES: dict[str, str] = {
    "branco": "Branco/Dourado",
    "dourado": "Branco/Dourado",
    "branco e dourado": "Branco/Dourado",
    "branco/dourado": "Branco/Dourado",
}


def _normalizar(texto: Any) -> str:
    """Minúsculas e sem acentos, para buscas tolerantes."""
    base = unicodedata.normalize("NFKD", str(texto or "").strip().casefold())
    return "".join(ch for ch in base if not unicodedata.combining(ch))


def _objeto_por_nome_normalizado(chave: str) -> dict[str, Any] | None:
    for item in OBJETOS_LITURGICOS:
        if _normalizar(item["nome"]) == chave:
            return dict(item)
    return None


def objeto_por_nome(nome: Any) -> dict[str, Any] | None:
    """Devolve os dados do objeto litúrgico pelo nome (ignora acentos e caixa)."""
    chave = _normalizar(nome)
    if not chave:
        return None
    encontrado = _objeto_por_nome_normalizado(chave)
    if encontrado is not None:
        return encontrado
    alias = _ALIASES_OBJETOS.get(chave)
    if alias:
        return _objeto_por_nome_normalizado(_normalizar(alias))
    return None


def cor_por_nome(nome: Any) -> dict[str, Any] | None:
    """Devolve os dados da cor litúrgica pelo nome (ignora acentos e caixa)."""
    chave = _normalizar(nome)
    if not chave:
        return None
    for item in CORES_LITURGICAS:
        if _normalizar(item["nome"]) == chave:
            return dict(item)
    alias = _ALIASES_CORES.get(chave)
    if alias:
        for item in CORES_LITURGICAS:
            if _normalizar(item["nome"]) == _normalizar(alias):
                return dict(item)
    return None


def item_do_guia(categoria_id: str, nome: Any) -> dict[str, Any] | None:
    """Busca um item (objeto, etapa da Missa ou cor) dentro de uma categoria."""
    chave = _normalizar(nome)
    for categoria in CATEGORIAS_GUIA:
        if categoria["id"] != categoria_id:
            continue
        for item in categoria["itens"]:
            if _normalizar(item["nome"]) == chave:
                return dict(item)
    return None
