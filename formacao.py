# -*- coding: utf-8 -*-
"""Conteúdo de formação litúrgica para os coroinhas.

Módulo sem dependências de Streamlit: guarda o guia dos objetos do altar e o
significado das cores litúrgicas usados na aba "📖 Formação & Quiz".
"""

from __future__ import annotations

from typing import Any

OBJETOS_LITURGICOS: tuple[dict[str, str], ...] = (
    {
        "nome": "Turíbulo",
        "icone": "🔥",
        "descricao": (
            "Incensário de metal com correntes. O coroinha o acompanha ou segura "
            "para incensar o altar, o Evangelho, as oferendas e o Santíssimo "
            "Sacramento."
        ),
    },
    {
        "nome": "Naveta",
        "icone": "⛵",
        "descricao": (
            "Pequeno vaso em forma de barco que guarda o incenso. Fica junto ao "
            "turíbulo e é levado ao sacerdote quando o incenso será colocado."
        ),
    },
    {
        "nome": "Credência",
        "icone": "🪑",
        "descricao": (
            "Mesinha lateral, geralmente ao lado do altar, onde ficam as galhetas, "
            "o manustérgio, a pala e o missal de apoio. É de lá que o coroinha "
            "busca o que o sacerdote precisa."
        ),
    },
    {
        "nome": "Galhetas",
        "icone": "🍶",
        "descricao": (
            "Dois pequenos jarros de vidro: um com água e outro com vinho. São "
            "levados ao altar pelo coroinha na apresentação das oferendas "
            "(ofertório)."
        ),
    },
    {
        "nome": "Corporal",
        "icone": "⬜",
        "descricao": (
            "Pano quadrado de linho branco, dobrado em três partes, que fica "
            "estendido no centro do altar. Sobre ele são colocados o cálice e a "
            "patena."
        ),
    },
    {
        "nome": "Sanguíneo",
        "icone": "🤍",
        "descricao": (
            "Pano de linho branco usado para enxugar o cálice e os lábios do "
            "sacerdote depois da comunhão. Também é chamado de sanguinho."
        ),
    },
    {
        "nome": "Pala",
        "icone": "🛡️",
        "descricao": (
            "Cartão quadrado, coberto por tecido ou metal, que cobre a abertura do "
            "cálice sobre o corporal, protegendo o vinho consagrado."
        ),
    },
    {
        "nome": "Manustérgio",
        "icone": "🤲",
        "descricao": (
            "Toalhinha de linho que o sacerdote usa para enxugar as mãos depois "
            "de lavá-las com a água das galhetas."
        ),
    },
    {
        "nome": "Missal",
        "icone": "📖",
        "descricao": (
            "Livro grande com as orações próprias de cada Missa. Fica sobre o "
            "altar ou na credência, aberto nas páginas do dia."
        ),
    },
)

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
        "nome": "Branco",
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
        "quando": "Paixão e mártires",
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
)


def objeto_por_nome(nome: Any) -> dict[str, str] | None:
    """Devolve os dados do objeto litúrgico pelo nome (sem diferenciar maiúsculas)."""
    chave = str(nome or "").strip().casefold()
    for item in OBJETOS_LITURGICOS:
        if item["nome"].casefold() == chave:
            return item
    return None


def cor_por_nome(nome: Any) -> dict[str, str] | None:
    """Devolve os dados da cor litúrgica pelo nome (sem diferenciar maiúsculas)."""
    chave = str(nome or "").strip().casefold()
    for item in CORES_LITURGICAS:
        if item["nome"].casefold() == chave:
            return item
    return None
