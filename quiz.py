# -*- coding: utf-8 -*-
"""Banco de perguntas e lógica do Quiz dos Coroinhas.

Módulo sem dependências de Streamlit: contém as 15 perguntas litúrgicas, o
sorteio de 5 perguntas por rodada (com alternativas embaralhadas) e a correção
das respostas.
"""

from __future__ import annotations

import random
from typing import Any, Iterable, Mapping

QUANTIDADE_POR_RODADA = 5

PERGUNTAS: tuple[dict[str, Any], ...] = (
    {
        "pergunta": "Qual objeto é usado para queimar incenso durante a Missa?",
        "alternativas": ("Turíbulo", "Naveta", "Credência", "Galhetas"),
        "correta": 0,
        "explicacao": (
            "O Turíbulo é o incensário de metal com correntes onde se coloca o "
            "incenso para incensar o altar, o Evangelho, as oferendas e o "
            "Santíssimo Sacramento."
        ),
    },
    {
        "pergunta": "O que a Naveta guarda?",
        "alternativas": ("A água", "O incenso", "O vinho", "As hóstias"),
        "correta": 1,
        "explicacao": (
            "A Naveta é o vaso em forma de barco que guarda o incenso que será "
            "colocado no Turíbulo."
        ),
    },
    {
        "pergunta": "O que as Galhetas contêm?",
        "alternativas": (
            "Pão e vinho",
            "Água e azeite",
            "Água e vinho",
            "Vinho e sal",
        ),
        "correta": 2,
        "explicacao": (
            "As Galhetas são dois jarros: um com água e outro com vinho, usados "
            "na apresentação das oferendas (ofertório)."
        ),
    },
    {
        "pergunta": "O que é o Corporal?",
        "alternativas": (
            "A toalha usada para enxugar as mãos do sacerdote",
            "O livro das leituras da Missa",
            "O vaso que guarda o incenso",
            "O pano quadrado de linho que fica no centro do altar sob o cálice e a patena",
        ),
        "correta": 3,
        "explicacao": (
            "O Corporal é o pano quadrangular de linho branco estendido no centro "
            "do altar; sobre ele ficam o cálice e a patena."
        ),
    },
    {
        "pergunta": "Para que serve o Sanguíneo?",
        "alternativas": (
            "Para enxugar o cálice e os lábios do sacerdote",
            "Para cobrir o cálice antes da consagração",
            "Para lavar as mãos do sacerdote",
            "Para guardar o pão consagrado",
        ),
        "correta": 0,
        "explicacao": (
            "O Sanguíneo (ou sanguinho) é o pano de linho usado para enxugar o "
            "cálice e os lábios do sacerdote após a comunhão."
        ),
    },
    {
        "pergunta": "O que é a Pala?",
        "alternativas": (
            "Um paninho para enxugar as mãos",
            "Um cartão quadrado que cobre o cálice",
            "Um jarro de vinho",
            "O livro de orações do sacerdote",
        ),
        "correta": 1,
        "explicacao": (
            "A Pala é um cartão quadrado, coberto por tecido ou metal, que cobre "
            "a abertura do cálice sobre o corporal."
        ),
    },
    {
        "pergunta": "O que é o Manustérgio?",
        "alternativas": (
            "O pano que cobre o altar",
            "O vaso da água",
            "O livro da Missa",
            "A toalhinha usada para enxugar as mãos do sacerdote",
        ),
        "correta": 3,
        "explicacao": (
            "O Manustérgio é a toalhinha de linho que o sacerdote usa para "
            "enxugar as mãos depois da lavagem."
        ),
    },
    {
        "pergunta": "Onde ficam as Galhetas e o Manustérgio durante a Missa?",
        "alternativas": (
            "Sobre a Credência",
            "Sobre o altar principal",
            "No chão da sacristia",
            "Dentro do Sacrário",
        ),
        "correta": 0,
        "explicacao": (
            "A Credência é a mesinha lateral onde ficam as Galhetas, o "
            "Manustérgio, a Pala e o Missal de apoio."
        ),
    },
    {
        "pergunta": "O que é o Missal?",
        "alternativas": (
            "O livro de cânticos da comunidade",
            "O calendário paroquial",
            "O livro com as orações da Missa",
            "A lista de nomes dos coroinhas",
        ),
        "correta": 2,
        "explicacao": (
            "O Missal é o livro que reúne as orações próprias de cada Missa, "
            "aberto nas páginas do dia."
        ),
    },
    {
        "pergunta": "Em qual tempo litúrgico usamos a cor Verde?",
        "alternativas": ("Tempo Comum", "Natal", "Quaresma", "Paixão"),
        "correta": 0,
        "explicacao": (
            "O Verde é usado na maior parte do ano, nos domingos e dias úteis do "
            "Tempo Comum, simbolizando esperança e crescimento na fé."
        ),
    },
    {
        "pergunta": "Qual cor é usada no Advento e na Quaresma?",
        "alternativas": ("Verde", "Roxo", "Branco", "Rosa"),
        "correta": 1,
        "explicacao": (
            "O Roxo marca os tempos de preparação e conversão: o Advento e a "
            "Quaresma."
        ),
    },
    {
        "pergunta": (
            "Qual cor é usada no Natal, na Páscoa e nas festas de Nossa Senhora?"
        ),
        "alternativas": (
            "Vermelho",
            "Roxo",
            "Verde",
            "Branco (ou dourado)",
        ),
        "correta": 3,
        "explicacao": (
            "O Branco (podendo ser substituído pelo dourado) é usado no Natal, na "
            "Páscoa e nas festas de Nosso Senhor, de Nossa Senhora e dos santos "
            "que não são mártires."
        ),
    },
    {
        "pergunta": "Em qual celebração usamos a cor Vermelha?",
        "alternativas": (
            "Domingo de Ramos e Pentecostes",
            "Quarta-feira de Cinzas",
            "Terceiro domingo do Advento",
            "Festa de São José",
        ),
        "correta": 0,
        "explicacao": (
            "O Vermelho é usado no Domingo de Ramos, na Sexta-feira Santa, no "
            "Pentecostes e nas festas dos mártires."
        ),
    },
    {
        "pergunta": "Em quais domingos especiais aparece a cor Rosa?",
        "alternativas": (
            "Em todos os domingos do Tempo Comum",
            "No 3º domingo do Advento (Gaudete) e no 4º domingo da Quaresma (Laetare)",
            "Na Páscoa e no Natal",
            "Em nenhum domingo do ano",
        ),
        "correta": 1,
        "explicacao": (
            "O Rosa é usado somente no 3º domingo do Advento (Gaudete) e no 4º "
            "domingo da Quaresma (Laetare), como sinal de alegria."
        ),
    },
    {
        "pergunta": "O que fazemos com o Turíbulo durante a Missa?",
        "alternativas": (
            "Guardamos as hóstias consagradas",
            "Lavamos as mãos do sacerdote",
            "Cobrimos o cálice",
            "Incensamos o altar, o Evangelho, as oferendas e o Santíssimo",
        ),
        "correta": 3,
        "explicacao": (
            "Com o Turíbulo incensamos o altar, o Evangelho, as oferendas e o "
            "Santíssimo Sacramento em sinal de oração e reverência."
        ),
    },
)


def sortear_perguntas(
    quantidade: int = QUANTIDADE_POR_RODADA,
    rng: random.Random | Any | None = None,
) -> list[dict[str, Any]]:
    """Sortea ``quantidade`` perguntas distintas e embaralha suas alternativas.

    Devolve uma lista de dicionários independentes (não altera ``PERGUNTAS``)
    com as chaves ``id``, ``pergunta``, ``alternativas``, ``correta`` e
    ``explicacao``; ``correta`` aponta para o índice já embaralhado.
    """
    try:
        total = int(quantidade)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Quantidade de perguntas inválida: {quantidade!r}.") from exc
    if total < 1 or total > len(PERGUNTAS):
        raise ValueError(
            f"A quantidade de perguntas deve estar entre 1 e {len(PERGUNTAS)}."
        )
    gerador = rng if rng is not None else random
    indices = gerador.sample(range(len(PERGUNTAS)), total)
    rodada: list[dict[str, Any]] = []
    for indice in indices:
        base = PERGUNTAS[indice]
        opcoes = list(enumerate(base["alternativas"]))
        gerador.shuffle(opcoes)
        alternativas = [texto for _, texto in opcoes]
        correta = next(
            posicao for posicao, (original, _) in enumerate(opcoes)
            if original == base["correta"]
        )
        rodada.append(
            {
                "id": indice,
                "pergunta": base["pergunta"],
                "alternativas": alternativas,
                "correta": correta,
                "explicacao": base["explicacao"],
            }
        )
    return rodada


def corrigir_resposta(pergunta: Mapping[str, Any], escolha: Any) -> bool:
    """Devolve ``True`` se a alternativa escolhida for a correta."""
    if escolha is None or isinstance(escolha, bool):
        return False
    try:
        indice = int(escolha)
    except (TypeError, ValueError):
        return False
    alternativas = pergunta.get("alternativas") or ()
    if not 0 <= indice < len(alternativas):
        return False
    try:
        correta = int(pergunta.get("correta"))
    except (TypeError, ValueError):
        return False
    return indice == correta


def calcular_acertos(respostas: Iterable[Any]) -> int:
    """Conta quantas respostas booleanas deram certo."""
    return sum(1 for resposta in respostas if bool(resposta))
