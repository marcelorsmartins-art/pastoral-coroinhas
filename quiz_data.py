# -*- coding: utf-8 -*-
"""Banco de 82 perguntas do Quiz dos Coroinhas.

As perguntas estão organizadas em três níveis progressivos:

* ``🌱 Primeiros Passos`` — objetos, cores e noções básicas;
* ``📖 Formação Litúrgica`` — vestes, partes da Missa e ritos;
* ``🔥 Desafio dos Veteranos / Cerimoniários`` — utensílios, livros,
  mobiliário e detalhes que exigem estudo do Guia de Formação Litúrgica.

Cada pergunta é um dicionário com ``nivel``, ``pergunta``, ``alternativas``
(4 opções), ``correta`` (índice da opção certa) e ``explicacao``.
"""

from __future__ import annotations

from typing import Any

NIVEL_INICIANTE = "🌱 Primeiros Passos"
NIVEL_FORMACAO = "📖 Formação Litúrgica"
NIVEL_VETERANOS = "🔥 Desafio dos Veteranos / Cerimoniários"
NIVEIS_QUIZ: tuple[str, ...] = (
    NIVEL_INICIANTE,
    NIVEL_FORMACAO,
    NIVEL_VETERANOS,
)


def _q(
    nivel: str,
    pergunta: str,
    alternativas: tuple[str, str, str, str],
    certa: str,
    explicacao: str,
) -> dict[str, Any]:
    """Monta uma pergunta a partir do texto da alternativa correta."""
    if certa not in alternativas:
        raise ValueError(f"Resposta correta fora das alternativas: {pergunta!r}")
    return {
        "nivel": nivel,
        "pergunta": pergunta,
        "alternativas": tuple(alternativas),
        "correta": alternativas.index(certa),
        "explicacao": explicacao,
    }


PERGUNTAS: tuple[dict[str, Any], ...] = (
    # ------------------------------------------------------------------
    # 🌱 Primeiros Passos — 25 perguntas
    # ------------------------------------------------------------------
    _q(
        NIVEL_INICIANTE,
        "Qual objeto é usado para queimar incenso durante a Missa?",
        ("Turíbulo", "Naveta", "Credência", "Galhetas"),
        "Turíbulo",
        "O Turíbulo é o incensário de metal com correntes onde se coloca o "
        "incenso para incensar o altar, o Evangelho, as oferendas e o "
        "Santíssimo Sacramento.",
    ),
    _q(
        NIVEL_INICIANTE,
        "O que a Naveta guarda?",
        ("A água", "O incenso", "O vinho", "As hóstias"),
        "O incenso",
        "A Naveta é o vaso em forma de barco que guarda o incenso em grãos que "
        "será colocado no Turíbulo.",
    ),
    _q(
        NIVEL_INICIANTE,
        "O que as Galhetas contêm?",
        ("Pão e vinho", "Água e azeite", "Água e vinho", "Vinho e sal"),
        "Água e vinho",
        "As Galhetas são dois jarros: um com água e outro com vinho, usados na "
        "apresentação das oferendas (ofertório).",
    ),
    _q(
        NIVEL_INICIANTE,
        "O que é o Corporal?",
        (
            "A toalha usada para enxugar as mãos do sacerdote",
            "O livro das leituras da Missa",
            "O vaso que guarda o incenso",
            "O pano quadrado de linho que fica no centro do altar sob o cálice e a patena",
        ),
        "O pano quadrado de linho que fica no centro do altar sob o cálice e a patena",
        "O Corporal é o pano quadrangular de linho branco estendido no centro "
        "do altar; sobre ele ficam o cálice e a patena.",
    ),
    _q(
        NIVEL_INICIANTE,
        "Para que serve o Sanguíneo?",
        (
            "Para enxugar o cálice e os lábios do sacerdote",
            "Para cobrir o cálice antes da consagração",
            "Para lavar as mãos do sacerdote",
            "Para guardar o pão consagrado",
        ),
        "Para enxugar o cálice e os lábios do sacerdote",
        "O Sanguíneo (ou sanguinho) é o pano de linho usado para enxugar o "
        "cálice e os lábios do sacerdote após a comunhão.",
    ),
    _q(
        NIVEL_INICIANTE,
        "O que é a Pala?",
        (
            "Um paninho para enxugar as mãos",
            "Um cartão quadrado que cobre o cálice",
            "Um jarro de vinho",
            "O livro de orações do sacerdote",
        ),
        "Um cartão quadrado que cobre o cálice",
        "A Pala é um cartão quadrado, coberto por tecido ou metal, que cobre a "
        "abertura do cálice sobre o corporal.",
    ),
    _q(
        NIVEL_INICIANTE,
        "O que é o Manustérgio?",
        (
            "O pano que cobre o altar",
            "O vaso da água",
            "O livro da Missa",
            "A toalhinha usada para enxugar as mãos do sacerdote",
        ),
        "A toalhinha usada para enxugar as mãos do sacerdote",
        "O Manustérgio é a toalhinha de linho que o sacerdote usa para enxugar "
        "as mãos depois da lavagem feita com o Lavabo.",
    ),
    _q(
        NIVEL_INICIANTE,
        "Onde ficam as Galhetas e o Manustérgio durante a Missa?",
        (
            "Sobre a Credência",
            "Sobre o altar principal",
            "No chão da sacristia",
            "Dentro do Sacrário",
        ),
        "Sobre a Credência",
        "A Credência é a mesinha lateral onde ficam as Galhetas, o "
        "Manustérgio, a Pala e o Missal de apoio.",
    ),
    _q(
        NIVEL_INICIANTE,
        "O que é o Missal?",
        (
            "O livro de cânticos da comunidade",
            "O calendário paroquial",
            "O livro com as orações da Missa",
            "A lista de nomes dos coroinhas",
        ),
        "O livro com as orações da Missa",
        "O Missal Romano é o livro que reúne as orações próprias de cada Missa, "
        "aberto nas páginas do dia.",
    ),
    _q(
        NIVEL_INICIANTE,
        "Em qual tempo litúrgico usamos a cor Verde?",
        ("Tempo Comum", "Natal", "Quaresma", "Paixão"),
        "Tempo Comum",
        "O Verde é usado na maior parte do ano, nos domingos e dias úteis do "
        "Tempo Comum, simbolizando esperança e crescimento na fé.",
    ),
    _q(
        NIVEL_INICIANTE,
        "Qual cor é usada no Advento e na Quaresma?",
        ("Verde", "Roxo", "Branco", "Rosa"),
        "Roxo",
        "O Roxo marca os tempos de preparação e conversão: o Advento e a "
        "Quaresma.",
    ),
    _q(
        NIVEL_INICIANTE,
        "Qual cor é usada no Natal, na Páscoa e nas festas de Nossa Senhora?",
        ("Vermelho", "Roxo", "Verde", "Branco/Dourado"),
        "Branco/Dourado",
        "O Branco (podendo ser substituído pelo dourado) é usado no Natal, na "
        "Páscoa e nas festas de Nosso Senhor, de Nossa Senhora e dos santos que "
        "não são mártires.",
    ),
    _q(
        NIVEL_INICIANTE,
        "Em qual celebração usamos a cor Vermelha?",
        (
            "Domingo de Ramos e Pentecostes",
            "Quarta-feira de Cinzas",
            "Terceiro domingo do Advento",
            "Festa de São José",
        ),
        "Domingo de Ramos e Pentecostes",
        "O Vermelho é usado no Domingo de Ramos, na Sexta-feira Santa, no "
        "Pentecostes e nas festas dos mártires.",
    ),
    _q(
        NIVEL_INICIANTE,
        "Em quais domingos especiais aparece a cor Rosa?",
        (
            "Em todos os domingos do Tempo Comum",
            "No 3º domingo do Advento (Gaudete) e no 4º domingo da Quaresma (Laetare)",
            "Na Páscoa e no Natal",
            "Em nenhum domingo do ano",
        ),
        "No 3º domingo do Advento (Gaudete) e no 4º domingo da Quaresma (Laetare)",
        "O Rosa é usado somente no 3º domingo do Advento (Gaudete) e no 4º "
        "domingo da Quaresma (Laetare), como sinal de alegria.",
    ),
    _q(
        NIVEL_INICIANTE,
        "O que fazemos com o Turíbulo durante a Missa?",
        (
            "Guardamos as hóstias consagradas",
            "Lavamos as mãos do sacerdote",
            "Cobrimos o cálice",
            "Incensamos o altar, o Evangelho, as oferendas e o Santíssimo",
        ),
        "Incensamos o altar, o Evangelho, as oferendas e o Santíssimo",
        "Com o Turíbulo incensamos o altar, o Evangelho, as oferendas e o "
        "Santíssimo Sacramento em sinal de oração e reverência.",
    ),
    _q(
        NIVEL_INICIANTE,
        "Qual recipiente sagrado recebe o vinho que será consagrado?",
        ("Cálice", "Patena", "Cibório", "Âmbula"),
        "Cálice",
        "O Cálice é o recipiente sagrado onde o vinho é colocado para ser "
        "consagrado no Sangue de Cristo.",
    ),
    _q(
        NIVEL_INICIANTE,
        "Qual pequeno prato dourado recebe a hóstia grande do sacerdote?",
        ("Patena", "Galhetas", "Teca", "Pala"),
        "Patena",
        "A Patena é o pequeno prato dourado onde se coloca a hóstia grande do "
        "sacerdote, simbolizando o Corpo de Cristo.",
    ),
    _q(
        NIVEL_INICIANTE,
        "Qual vaso sagrado é usado para conter e distribuir as hóstias consagradas aos fiéis?",
        ("Âmbula", "Cibório", "Cálice", "Ostensório"),
        "Âmbula",
        "A Âmbula é o vaso sagrado usado para conter e distribuir as hóstias "
        "consagradas aos fiéis.",
    ),
    _q(
        NIVEL_INICIANTE,
        "Qual peça solene em forma de sol é usada para expor o Santíssimo Sacramento?",
        ("Ostensório (Custódia)", "Teca", "Cibório", "Píxide"),
        "Ostensório (Custódia)",
        "O Ostensório, também chamado de Custódia, é a peça solene em forma de "
        "sol usada para expor o Santíssimo Sacramento à adoração dos fiéis.",
    ),
    _q(
        NIVEL_INICIANTE,
        "O que é a Hóstia usada na Missa?",
        (
            "Pão doce com fermento que simboliza a festa",
            "Pão ázimo (sem fermento) que se torna o Corpo de Cristo na consagração",
            "Um pedaço de cera abençoado",
            "Um tecido branco que cobre o altar",
        ),
        "Pão ázimo (sem fermento) que se torna o Corpo de Cristo na consagração",
        "A Hóstia é o pão ázimo (sem fermento) que se torna o Corpo de Cristo "
        "na consagração: hóstia magna para o sacerdote e partículas para os "
        "fiéis.",
    ),
    _q(
        NIVEL_INICIANTE,
        "Onde fica guardada a Eucaristia fora do momento da Missa?",
        ("No Sacrário (Tabernáculo)", "Na Credência", "No Ambão", "No Faldistório"),
        "No Sacrário (Tabernáculo)",
        "O Sacrário, ou Tabernáculo, é o local digno e seguro onde fica "
        "guardada a Eucaristia.",
    ),
    _q(
        NIVEL_INICIANTE,
        "Qual é a mesa central do sacrifício eucarístico na igreja?",
        ("O Altar", "A Credência", "O Ambão", "O Faldistório"),
        "O Altar",
        "O Altar é a mesa central do sacrifício eucarístico; no centro dele "
        "fica a Pedra D'Ara, onde se guardam relíquias de mártires.",
    ),
    _q(
        NIVEL_INICIANTE,
        "De onde são proclamadas as leituras, o Salmo e o Evangelho?",
        ("Do Ambão", "Do Sacrário", "Da Sacristia", "Da Credência"),
        "Do Ambão",
        "O Ambão é a Mesa da Palavra, de onde são proclamadas as leituras, o "
        "Salmo e o Evangelho.",
    ),
    _q(
        NIVEL_INICIANTE,
        "Qual é a sala onde os ministros e coroinhas se preparam antes da Missa?",
        ("A Sacristia", "O Presbitério", "O Ambão", "A Capela do Santíssimo"),
        "A Sacristia",
        "A Sacristia é a sala onde os ministros e coroinhas se preparam, "
        "vestem os paramentos e organizam os objetos para a celebração.",
    ),
    _q(
        NIVEL_INICIANTE,
        "Qual veste longa branca ou neutra lembra a pureza do Batismo?",
        ("Alva ou Túnica", "Casula", "Estola", "Dalmática"),
        "Alva ou Túnica",
        "A Alva ou Túnica é a veste longa branca ou neutra usada pelos "
        "ministros e coroinhas, lembrando a pureza do Batismo.",
    ),
    # ------------------------------------------------------------------
    # 📖 Formação Litúrgica — 22 perguntas
    # ------------------------------------------------------------------
    _q(
        NIVEL_FORMACAO,
        "Qual cordão ajusta a túnica ou a alva na cintura?",
        ("Cíngulo", "Estola", "Amito", "Casula"),
        "Cíngulo",
        "O Cíngulo é o cordão que ajusta a túnica/alva na cintura.",
    ),
    _q(
        NIVEL_FORMACAO,
        "Qual faixa usada sobre os ombros pelos ministros ordenados simboliza autoridade e serviço?",
        ("Estola", "Cíngulo", "Pala", "Amito"),
        "Estola",
        "A Estola é usada sobre os ombros pelos ministros ordenados (bispos, "
        "padres e diáconos), simbolizando autoridade e serviço.",
    ),
    _q(
        NIVEL_FORMACAO,
        "Qual manto solene o sacerdote usa para presidir a Missa, seguindo a cor litúrgica do dia?",
        ("Casula", "Dalmática", "Alva", "Sobrepeliz"),
        "Casula",
        "A Casula é o manto solene usado pelo sacerdote que preside a Missa, "
        "acompanhando a cor litúrgica do dia.",
    ),
    _q(
        NIVEL_FORMACAO,
        "Qual veste é própria do diácono nas celebrações solenes?",
        ("Dalmática", "Casula", "Estola", "Cíngulo"),
        "Dalmática",
        "A Dalmática é a veste própria do diácono nas celebrações solenes.",
    ),
    _q(
        NIVEL_FORMACAO,
        "Qual é o traje tradicional dos coroinhas, com batina por baixo e sobrepeliz branca por cima?",
        ("Batina e Sobrepeliz", "Alva e Cíngulo", "Casula e Estola", "Amito e Pala"),
        "Batina e Sobrepeliz",
        "O traje tradicional dos coroinhas é a Batina (vermelha ou preta) por "
        "baixo e a Sobrepeliz branca por cima.",
    ),
    _q(
        NIVEL_FORMACAO,
        "Qual conjunto é usado para aspergir água benta no povo e nos objetos?",
        ("Caldeirinha e Asperges", "Turíbulo e Naveta", "Lavabo e Manustérgio", "Galhetas e Pala"),
        "Caldeirinha e Asperges",
        "A Caldeirinha é o recipiente portátil de água benta e o Asperges é o "
        "instrumento usado para aspergir o povo e os objetos.",
    ),
    _q(
        NIVEL_FORMACAO,
        "Qual objeto o coroinha toca nos momentos solenes da Consagração para chamar a atenção da assembleia?",
        ("Sineta / Carrilhão", "Turíbulo", "Crucifixo", "Naveta"),
        "Sineta / Carrilhão",
        "A Sineta, também chamada de Carrilhão, é tocada pelo coroinha nos "
        "momentos solenes da Consagração.",
    ),
    _q(
        NIVEL_FORMACAO,
        "Qual objeto é levado à frente das procissões e lembra o sacrifício de Cristo?",
        ("Crucifixo / Cruz Processional", "Ostensório", "Cibório", "Lecionário"),
        "Crucifixo / Cruz Processional",
        "O Crucifixo está presente sobre o altar e a Cruz Processional é "
        "levada à frente das procissões, lembrando o sacrifício de Cristo.",
    ),
    _q(
        NIVEL_FORMACAO,
        "As velas e castiçais usados no altar e nas procissões simbolizam o quê?",
        (
            "Cristo como a Luz do Mundo",
            "A presença dos anjos",
            "O fim do Tempo Comum",
            "A água do Batismo",
        ),
        "Cristo como a Luz do Mundo",
        "As Velas e Castiçais são usadas no altar e nas procissões, "
        "simbolizando Cristo como a Luz do Mundo.",
    ),
    _q(
        NIVEL_FORMACAO,
        "Qual é o nome do espaço elevado ao redor do altar?",
        ("Presbitério", "Sacristia", "Credência", "Sacrário"),
        "Presbitério",
        "O Presbitério é o espaço elevado ao redor do altar, onde ficam o "
        "altar, o ambão e a sede; a Sacristia é a sala de preparação.",
    ),
    _q(
        NIVEL_FORMACAO,
        "Qual é a primeira parte da Santa Missa?",
        ("Ritos Iniciais", "Liturgia da Palavra", "Ofertório", "Ritos Finais"),
        "Ritos Iniciais",
        "Os Ritos Iniciais abrem a celebração: canto de entrada, saudação, ato "
        "penitencial, Glória (quando prescrito) e oração coletora.",
    ),
    _q(
        NIVEL_FORMACAO,
        "Em que parte da Missa são apresentados o pão e o vinho no altar?",
        ("Ofertório", "Consagração", "Comunhão", "Ritos Iniciais"),
        "Ofertório",
        "No Ofertório acontece a apresentação do pão e do vinho, a lavagem das "
        "mãos e a oração sobre as oferendas.",
    ),
    _q(
        NIVEL_FORMACAO,
        "Em que momento o pão e o vinho se tornam o Corpo e o Sangue de Cristo?",
        ("Consagração", "Ofertório", "Comunhão", "Liturgia da Palavra"),
        "Consagração",
        "Na Consagração o sacerdote pronuncia as palavras de Jesus: o pão se "
        "torna o Corpo de Cristo e o vinho, o Sangue de Cristo.",
    ),
    _q(
        NIVEL_FORMACAO,
        "Qual deve ser a postura do coroinha durante a Consagração?",
        (
            "Ajoelhar-se em silêncio e tocar a sineta nos momentos previstos",
            "Conversar com os colegas",
            "Sair da igreja para buscar os objetos",
            "Ficar de costas para o altar",
        ),
        "Ajoelhar-se em silêncio e tocar a sineta nos momentos previstos",
        "Durante a Consagração o coroinha se ajoelha em silêncio, acompanha o "
        "rito com reverência e toca a Sineta nos momentos previstos.",
    ),
    _q(
        NIVEL_FORMACAO,
        "Qual gesto acontece antes da Comunhão, como sinal de reconciliação entre os fiéis?",
        ("Rito da Paz", "Aspersão", "Ofertório", "Bênção final"),
        "Rito da Paz",
        "O Rito da Paz acontece antes da Comunhão, quando os fiéis trocam um "
        "gesto de paz como sinal de unidade em Cristo.",
    ),
    _q(
        NIVEL_FORMACAO,
        "Qual oração o sacerdote reza com a assembleia antes da Comunhão?",
        ("Pai-Nosso", "Salve-Rainha", "Ave-Maria", "Credo"),
        "Pai-Nosso",
        "O Pai-Nosso é rezado pelo sacerdote e pela assembleia antes da "
        "Comunhão, dentro do Rito da Comunhão.",
    ),
    _q(
        NIVEL_FORMACAO,
        "O que é a fração do Pão na Missa?",
        (
            "O momento em que o sacerdote parte a hóstia consagrada",
            "O corte do pão comum antes da Missa",
            "A coleta das oferendas dos fiéis",
            "A leitura do Evangelho",
        ),
        "O momento em que o sacerdote parte a hóstia consagrada",
        "A fração do Pão é o momento em que o sacerdote parte a hóstia "
        "consagrada antes de distribuir a Comunhão.",
    ),
    _q(
        NIVEL_FORMACAO,
        "O que significa a despedida 'Ite, missa est'?",
        (
            "Ide, a Missa foi concluída / ide em missão",
            "Senhor, tem piedade",
            "Glória a Deus nas alturas",
            "Tomai e comei",
        ),
        "Ide, a Missa foi concluída / ide em missão",
        "A despedida 'Ite, missa est' encerra a Missa e envia os fiéis para "
        "viverem na vida cotidiana o que celebraram.",
    ),
    _q(
        NIVEL_FORMACAO,
        "Qual é a última parte da Santa Missa?",
        ("Ritos Finais", "Comunhão", "Consagração", "Liturgia da Palavra"),
        "Ritos Finais",
        "Os Ritos Finais incluem a bênção final, a despedida e a procissão de "
        "saída.",
    ),
    _q(
        NIVEL_FORMACAO,
        "O que o coroinha deve fazer nos Ritos Finais?",
        (
            "Acompanhar a procissão de saída, organizar os objetos e fazer reverência ao altar",
            "Correr para fora da igreja antes do sacerdote",
            "Apagar todas as luzes durante a bênção",
            "Guardar o Missal antes da comunhão",
        ),
        "Acompanhar a procissão de saída, organizar os objetos e fazer reverência ao altar",
        "Nos Ritos Finais o coroinha acompanha a procissão de saída, ajuda a "
        "organizar os objetos na credência e na sacristia e faz reverência ao "
        "altar antes de sair.",
    ),
    _q(
        NIVEL_FORMACAO,
        "Em quais celebrações a Igreja usa a cor litúrgica Preta?",
        (
            "Na Sexta-feira Santa e nas exéquias / missas pelos fiéis defuntos",
            "No Natal e na Páscoa",
            "No Tempo Comum",
            "No Domingo de Ramos",
        ),
        "Na Sexta-feira Santa e nas exéquias / missas pelos fiéis defuntos",
        "O Preto é usado na Sexta-feira Santa (Paixão do Senhor) e nas missas "
        "de exéquias e sufrágio pelos fiéis defuntos, podendo ser substituído "
        "pelo roxo.",
    ),
    _q(
        NIVEL_FORMACAO,
        "O que é o Evangeliário?",
        (
            "O livro que contém os textos dos Evangelhos, entronizado nas celebrações solenes",
            "O livro das orações do sacerdote",
            "O livro de cânticos da comunidade",
            "O livro de registro dos batizados",
        ),
        "O livro que contém os textos dos Evangelhos, entronizado nas celebrações solenes",
        "O Evangeliário é o livro que contém os textos dos Evangelhos e é "
        "entronizado e incensado nas celebrações solenes.",
    ),
    # ------------------------------------------------------------------
    # 🔥 Desafio dos Veteranos / Cerimoniários — 35 perguntas
    # ------------------------------------------------------------------
    _q(
        NIVEL_VETERANOS,
        "Qual pequeno estojo metálico é usado para levar a Eucaristia aos enfermos?",
        ("Teca", "Cibório", "Âmbula", "Ostensório"),
        "Teca",
        "A Teca é o pequeno estojo metálico usado pelos ministros ou "
        "sacerdotes para levar a Eucaristia aos enfermos.",
    ),
    _q(
        NIVEL_VETERANOS,
        "Qual vaso sagrado, com tampa e cruz no topo, guarda a Eucaristia dentro do Sacrário?",
        ("Cibório", "Teca", "Patena", "Cálice"),
        "Cibório",
        "O Cibório é o vaso sagrado com tampa e cruz no topo, usado para "
        "guardar a Eucaristia dentro do Sacrário.",
    ),
    _q(
        NIVEL_VETERANOS,
        "Qual conjunto de bacia e jarro é usado pelo sacerdote para lavar as mãos no ofertório?",
        ("Lavabo", "Galhetas", "Caldeirinha", "Turíbulo"),
        "Lavabo",
        "O Lavabo é o conjunto de bacia e jarro usado com o Manustérgio "
        "(toalhinha) para o sacerdote lavar e enxugar as mãos no ofertório.",
    ),
    _q(
        NIVEL_VETERANOS,
        "Qual livro reúne as leituras bíblicas, salmos e evangelhos proclamados no ambão?",
        ("Lecionário", "Missal Romano", "Cânone", "Martirológio"),
        "Lecionário",
        "O Lecionário contém as leituras bíblicas, salmos e evangelhos usados "
        "no ambão, organizados em Semanal, Dominical e Santoral.",
    ),
    _q(
        NIVEL_VETERANOS,
        "O que é a Pedra D'Ara?",
        (
            "A pedra sagrada no centro do altar onde se guardam relíquias de mártires",
            "A pedra de amolar os objetos de metal",
            "O degrau de acesso ao ambão",
            "A tampa do Sacrário",
        ),
        "A pedra sagrada no centro do altar onde se guardam relíquias de mártires",
        "A Pedra D'Ara é a pedra sagrada no centro do altar, onde se guardam "
        "relíquias de mártires; o conjunto forma o Altar.",
    ),
    _q(
        NIVEL_VETERANOS,
        "Qual pano branco é colocado ao redor do pescoço e dos ombros antes de vestir a alva?",
        ("Amito", "Cíngulo", "Estola", "Sanguíneo"),
        "Amito",
        "O Amito é o pano branco colocado ao redor do pescoço e ombros antes de "
        "vestir a Alva ou Túnica.",
    ),
    _q(
        NIVEL_VETERANOS,
        "Quais óleos são guardados nos Vasos dos Santos Óleos?",
        (
            "Óleo dos Catecúmenos, Óleo dos Enfermos e Santo Crisma",
            "Apenas água benta e azeite comum",
            "Vinho, água e incenso",
            "Óleo de cozinha e cera de vela",
        ),
        "Óleo dos Catecúmenos, Óleo dos Enfermos e Santo Crisma",
        "Os Vasos dos Santos Óleos são os recipientes que guardam o Óleo dos "
        "Catecúmenos, o Óleo dos Enfermos e o Santo Crisma.",
    ),
    _q(
        NIVEL_VETERANOS,
        "Qual assento especial, sem encosto, é usado pelo bispo em celebrações pontificais?",
        ("Faldistório", "Credência", "Sacrário", "Presbitério"),
        "Faldistório",
        "O Faldistório é o assento especial sem encosto usado pelo bispo em "
        "celebrações pontificais.",
    ),
    _q(
        NIVEL_VETERANOS,
        "O que é a hóstia magna?",
        (
            "A hóstia grande que o sacerdote consagra e recebe na comunhão",
            "Uma hóstia do tamanho de um prato usada para decoração",
            "O pão distribuído apenas aos catecúmenos",
            "A partícula que sobra para os enfermos",
        ),
        "A hóstia grande que o sacerdote consagra e recebe na comunhão",
        "A Hóstia magna é a hóstia grande destinada ao sacerdote; as partículas "
        "menores são distribuídas aos fiéis na comunhão.",
    ),
    _q(
        NIVEL_VETERANOS,
        "Qual é o nome da invocação do Espírito Santo sobre o pão e o vinho na Oração Eucarística?",
        ("Epiclese", "Doxologia", "Elevação", "Purificação"),
        "Epiclese",
        "A Epiclese é a invocação do Espírito Santo sobre o pão e o vinho, "
        "pedindo que se tornem o Corpo e o Sangue de Cristo.",
    ),
    _q(
        NIVEL_VETERANOS,
        "O que é o Cânone da Missa?",
        (
            "A Oração Eucarística central da Missa",
            "O livro das leituras do ambão",
            "O canto de entrada da celebração",
            "A lista de intenções dos fiéis",
        ),
        "A Oração Eucarística central da Missa",
        "O Cânone é a Oração Eucarística central da Missa, que contém o "
        "relato da instituição da Eucaristia e a consagração.",
    ),
    _q(
        NIVEL_VETERANOS,
        "Quais são os três tipos de Lecionário citados no guia?",
        ("Semanal, Dominical e Santoral", "Diário, Mensal e Anual", "Maior, Menor e Solene", "Antigo, Novo e Apócrifo"),
        "Semanal, Dominical e Santoral",
        "O Lecionário é organizado em Semanal (dias úteis), Dominical (domingos "
        "e festas) e Santoral (festas dos santos).",
    ),
    _q(
        NIVEL_VETERANOS,
        "Qual é a ordem correta das grandes partes da Santa Missa?",
        (
            "Ritos Iniciais, Liturgia da Palavra, Liturgia Eucarística e Ritos Finais",
            "Liturgia da Palavra, Ritos Iniciais, Ritos Finais e Comunhão",
            "Ritos Finais, Ofertório, Ritos Iniciais e Palavra",
            "Consagração, Ritos Iniciais, Palavra e Ritos Finais",
        ),
        "Ritos Iniciais, Liturgia da Palavra, Liturgia Eucarística e Ritos Finais",
        "A Missa se estrutura em Ritos Iniciais, Liturgia da Palavra, Liturgia "
        "Eucarística (Ofertório, Consagração e Comunhão) e Ritos Finais.",
    ),
    _q(
        NIVEL_VETERANOS,
        "Qual é a diferença entre o Missal Romano e o Lecionário?",
        (
            "O Missal traz as orações do sacerdote; o Lecionário traz as leituras da Palavra",
            "O Missal é usado no ambão; o Lecionário fica no altar",
            "Os dois são exatamente iguais",
            "O Missal contém apenas cânticos; o Lecionário contém apenas salmos",
        ),
        "O Missal traz as orações do sacerdote; o Lecionário traz as leituras da Palavra",
        "O Missal Romano reúne as orações próprias do sacerdote no altar, "
        "enquanto o Lecionário contém as leituras, salmos e evangelhos "
        "proclamados no ambão.",
    ),
    _q(
        NIVEL_VETERANOS,
        "Qual livro contém apenas os Evangelhos proclamados na Santa Missa e é levado em destaque na procissão de entrada?",
        ("Evangeliário", "Lecionário", "Missal Romano", "Cânone"),
        "Evangeliário",
        "O Evangeliário é o livro sagrado e ornamentado que contém apenas os "
        "Evangelhos proclamados na Santa Missa. É levado em destaque na "
        "procissão de entrada pelo diácono ou leitor, colocado sobre o altar e "
        "levado ao ambão para a proclamação do Evangelho.",
    ),
    _q(
        NIVEL_VETERANOS,
        "Qual é a diferença entre o Evangeliário, o Lecionário e o Missal Romano?",
        (
            "O Evangeliário traz só os Evangelhos e entra na procissão; o Lecionário reúne as leituras, salmos e evangelhos do ambão; o Missal traz as orações do sacerdote no altar",
            "O Evangeliário traz as orações do sacerdote; o Lecionário traz só os Evangelhos; o Missal traz as leituras",
            "Os três livros contêm exatamente os mesmos textos e são usados no mesmo lugar",
            "O Evangeliário é usado apenas no altar; o Lecionário na procissão; o Missal no ambão",
        ),
        "O Evangeliário traz só os Evangelhos e entra na procissão; o Lecionário reúne as leituras, salmos e evangelhos do ambão; o Missal traz as orações do sacerdote no altar",
        "O Evangeliário contém apenas os Evangelhos proclamados na Santa Missa "
        "e é levado em destaque na procissão de entrada; o Lecionário contém as "
        "leituras, salmos e evangelhos usados no ambão; o Missal Romano contém "
        "as orações próprias do sacerdote no altar.",
    ),
    _q(
        NIVEL_VETERANOS,
        "Qual é a diferença entre Presbitério e Sacristia?",
        (
            "O Presbitério é o espaço elevado ao redor do altar; a Sacristia é a sala de preparação",
            "O Presbitério é a sala de preparação; a Sacristia é o espaço do altar",
            "São dois nomes para o mesmo lugar",
            "O Presbitério fica na rua; a Sacristia fica na praça",
        ),
        "O Presbitério é o espaço elevado ao redor do altar; a Sacristia é a sala de preparação",
        "O Presbitério é o espaço elevado ao redor do altar, onde se celebra; "
        "a Sacristia é a sala onde os ministros e coroinhas se preparam.",
    ),
    _q(
        NIVEL_VETERANOS,
        "Qual é a ordem usual das vestes do sacerdote ao se paramentar para a Missa?",
        (
            "Amito, Alva, Cíngulo, Estola e Casula",
            "Casula, Estola, Amito, Cíngulo e Alva",
            "Estola, Casula, Alva, Amito e Cíngulo",
            "Dalmática, Estola, Alva, Cíngulo e Casula",
        ),
        "Amito, Alva, Cíngulo, Estola e Casula",
        "O sacerdote veste o Amito, a Alva (ou Túnica), o Cíngulo, a Estola e, "
        "por fim, a Casula com a cor litúrgica do dia.",
    ),
    _q(
        NIVEL_VETERANOS,
        "Qual veste branca o coroinha veste por cima da batina?",
        ("Sobrepeliz", "Casula", "Dalmática", "Estola"),
        "Sobrepeliz",
        "A Sobrepeliz é a veste branca usada por cima da Batina pelos "
        "coroinhas; o conjunto é o traje tradicional dos coroinhas.",
    ),
    _q(
        NIVEL_VETERANOS,
        "Em quais momentos solenes da Consagração a sineta costuma ser tocada?",
        (
            "Na elevação da hóstia, na elevação do cálice e ao final da doxologia",
            "Somente durante a homilia",
            "Na procissão de entrada e na despedida",
            "Durante a leitura do Salmo responsorial",
        ),
        "Na elevação da hóstia, na elevação do cálice e ao final da doxologia",
        "A Sineta ou Carrilhão é tocada nos momentos solenes da Consagração: "
        "na elevação da hóstia, na elevação do cálice e ao final da doxologia.",
    ),
    _q(
        NIVEL_VETERANOS,
        "O que o coroinha deve fazer logo após a Missa?",
        (
            "Ajudar a organizar e guardar os objetos na credência e na sacristia, fazendo reverência ao altar",
            "Deixar todos os objetos espalhados sobre o altar",
            "Sair correndo sem olhar para o altar",
            "Apagar as velas com as mãos",
        ),
        "Ajudar a organizar e guardar os objetos na credência e na sacristia, fazendo reverência ao altar",
        "Após a Missa, o coroinha ajuda a organizar e guardar os objetos na "
        "credência e na sacristia, e faz reverência ao altar antes de sair.",
    ),
    _q(
        NIVEL_VETERANOS,
        "O que fica preparado na Credência para ser levado ao altar durante a Missa?",
        (
            "Galhetas, Manustérgio, Pala, Lavabo e Missal de apoio",
            "Somente o Cibório e os Vasos dos Santos Óleos",
            "O Faldistório e a Cátedra",
            "O Lecionário e o Evangeliário exclusivamente",
        ),
        "Galhetas, Manustérgio, Pala, Lavabo e Missal de apoio",
        "A Credência é a mesinha lateral onde ficam preparados os objetos que "
        "serão levados ao altar, como Galhetas, Manustérgio, Pala, Lavabo e o "
        "Missal de apoio.",
    ),
    _q(
        NIVEL_VETERANOS,
        "Qual é a ordem correta dos Ritos Iniciais da Missa?",
        (
            "Canto de entrada, saudação, ato penitencial, Glória e oração coletora",
            "Oração coletora, Glória, ato penitencial, saudação e canto de entrada",
            "Ato penitencial, homilia, Glória, canto de entrada e oração coletora",
            "Canto de entrada, Evangelho, Credo, Glória e bênção final",
        ),
        "Canto de entrada, saudação, ato penitencial, Glória e oração coletora",
        "Os Ritos Iniciais seguem esta ordem: canto de entrada, saudação, ato "
        "penitencial, Glória (quando prescrito) e oração coletora.",
    ),
    _q(
        NIVEL_VETERANOS,
        "Em que momento da Missa professamos o Credo?",
        (
            "Depois da homilia, dentro da Liturgia da Palavra",
            "Antes do canto de entrada",
            "Depois da bênção final",
            "Durante o Ofertório, antes das Galhetas",
        ),
        "Depois da homilia, dentro da Liturgia da Palavra",
        "O Credo é professado depois da homilia, dentro da Liturgia da "
        "Palavra, como resposta de fé à Palavra proclamada.",
    ),
    _q(
        NIVEL_VETERANOS,
        "O que são as Orações dos Fiéis?",
        (
            "Preces universais apresentadas ao final da Liturgia da Palavra",
            "Orações pessoais feitas em silêncio na sacristia",
            "As orações de ação de graças após a comunhão",
            "Os cânticos do Salmo responsorial",
        ),
        "Preces universais apresentadas ao final da Liturgia da Palavra",
        "As Orações dos Fiéis são preces universais apresentadas ao final da "
        "Liturgia da Palavra, pedindo pelas necessidades da Igreja e do mundo.",
    ),
    _q(
        NIVEL_VETERANOS,
        "O que acontece no Ofertório além da apresentação do pão e do vinho?",
        (
            "A lavagem das mãos e a oração sobre as oferendas",
            "A proclamação do Evangelho",
            "A distribuição da Comunhão",
            "A bênção final da Missa",
        ),
        "A lavagem das mãos e a oração sobre as oferendas",
        "No Ofertório, além de apresentar o pão e o vinho com as Galhetas, o "
        "sacerdote lava as mãos com o Lavabo e o Manustérgio e reza a oração "
        "sobre as oferendas.",
    ),
    _q(
        NIVEL_VETERANOS,
        "O que vem logo depois da distribuição da Comunhão?",
        (
            "A oração pós-comunhão e os Ritos Finais",
            "O Ofertório e a Consagração",
            "A Liturgia da Palavra e o Credo",
            "O canto de entrada e o ato penitencial",
        ),
        "A oração pós-comunhão e os Ritos Finais",
        "Depois da distribuição da Comunhão vem a oração pós-comunhão e, em "
        "seguida, os Ritos Finais com a bênção e a despedida.",
    ),
    _q(
        NIVEL_VETERANOS,
        "Qual é o sentido da palavra 'Missa', ligada à despedida 'Ite, missa est'?",
        ("Envio / missão", "Sacrifício de morte", "Reunião de cozinha", "Silêncio absoluto"),
        "Envio / missão",
        "'Missa' está ligada à despedida 'Ite, missa est' (ide, é a "
        "despedida/envio): a celebração termina enviando os fiéis em missão.",
    ),
    _q(
        NIVEL_VETERANOS,
        "Qual é a diferença principal entre o Cibório e a Teca?",
        (
            "O Cibório guarda a Eucaristia no Sacrário; a Teca leva a Comunhão aos enfermos",
            "O Cibório é usado para lavar as mãos; a Teca guarda o incenso",
            "O Cibório é um livro; a Teca é uma vela",
            "Os dois são exatamente a mesma peça",
        ),
        "O Cibório guarda a Eucaristia no Sacrário; a Teca leva a Comunhão aos enfermos",
        "O Cibório é o vaso com tampa e cruz que guarda a Eucaristia dentro do "
        "Sacrário; a Teca é o pequeno estojo metálico que leva a Eucaristia aos "
        "enfermos.",
    ),
    _q(
        NIVEL_VETERANOS,
        "Por que a Batina e a Sobrepeliz são usadas pelos coroinhas?",
        (
            "São o traje tradicional do serviço ao altar, sinal de reverência e identidade",
            "Para substituir a alva do sacerdote",
            "Porque são obrigatórias apenas nas procissões de rua",
            "Para guardar os objetos litúrgicos nos bolsos",
        ),
        "São o traje tradicional do serviço ao altar, sinal de reverência e identidade",
        "A Batina e a Sobrepeliz formam o traje tradicional dos coroinhas, "
        "expressando reverência, serviço e identidade na celebração.",
    ),
    _q(
        NIVEL_VETERANOS,
        "Qual objeto o coroinha leva ao sacerdote para colocar o incenso no turíbulo?",
        ("Naveta", "Credência", "Teca", "Caldeirinha"),
        "Naveta",
        "A Naveta é o pequeno vaso em forma de barco que guarda o incenso em "
        "grãos; o coroinha a leva ao sacerdote para abastecer o Turíbulo.",
    ),
    _q(
        NIVEL_VETERANOS,
        "Qual é a diferença entre o Turíbulo e a Naveta?",
        (
            "O Turíbulo queima o incenso; a Naveta guarda os grãos de incenso",
            "O Turíbulo guarda a água benta; a Naveta guarda o vinho",
            "O Turíbulo é um livro; a Naveta é um assento",
            "Os dois servem para lavar as mãos do sacerdote",
        ),
        "O Turíbulo queima o incenso; a Naveta guarda os grãos de incenso",
        "O Turíbulo é o incensário suspenso por correntes onde o incenso é "
        "queimado; a Naveta é o vaso em forma de barco que guarda o incenso em "
        "grãos.",
    ),
    _q(
        NIVEL_VETERANOS,
        "Em quais momentos o Ostensório (Custódia) é utilizado?",
        (
            "Na exposição e adoração do Santíssimo Sacramento e na bênção do Santíssimo",
            "Na proclamação das leituras no ambão",
            "Na lavagem das mãos do sacerdote",
            "Na guarda do incenso em grãos",
        ),
        "Na exposição e adoração do Santíssimo Sacramento e na bênção do Santíssimo",
        "O Ostensório, ou Custódia, é a peça em forma de sol usada para expor "
        "o Santíssimo Sacramento à adoração dos fiéis e para a bênção do "
        "Santíssimo.",
    ),
    _q(
        NIVEL_VETERANOS,
        "Qual é a diferença entre a Patena e o Cálice?",
        (
            "A Patena recebe a hóstia do sacerdote; o Cálice recebe o vinho",
            "A Patena recebe o vinho; o Cálice recebe a hóstia",
            "A Patena guarda o incenso; o Cálice guarda a água benta",
            "Os dois são usados para enxugar as mãos",
        ),
        "A Patena recebe a hóstia do sacerdote; o Cálice recebe o vinho",
        "A Patena é o pequeno prato dourado onde se coloca a hóstia grande do "
        "sacerdote; o Cálice é o recipiente sagrado onde o vinho é consagrado "
        "no Sangue de Cristo.",
    ),
    _q(
        NIVEL_VETERANOS,
        "Qual é o nome do conjunto formado pelo pano quadrado do altar, o pano que enxuga o cálice e o cartão que o cobre?",
        (
            "Corporal, Sanguíneo e Pala",
            "Amito, Cíngulo e Estola",
            "Lavabo, Galhetas e Turíbulo",
            "Cibório, Teca e Ostensório",
        ),
        "Corporal, Sanguíneo e Pala",
        "O Corporal é o pano quadrado de linho estendido no centro do altar; o "
        "Sanguíneo enxuga o cálice e os lábios do sacerdote; a Pala cobre a "
        "abertura do cálice.",
    ),
)
