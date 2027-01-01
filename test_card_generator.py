# -*- coding: utf-8 -*-
"""Testes do card_generator (executar: python -m unittest -v test_card_generator)."""

from __future__ import annotations

import io
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from PIL import Image, ImageStat

import card_generator as cg


def dados_exemplo() -> dict:
    return {
        "data_missa": "2026-01-18",
        "dia_semana": "Domingo",
        "capela": "Capela São José",
        "responsaveis": "Maria Clara e João Pedro",
        "funcoes": {
            "Procissão": ["Ana Clara", "Bruno Souza"],
            "Cruciferário": "Carla Dias",
            "Microfone": "Diego Lima",
            "Librífero": ["Ana Clara", "Beatriz Nunes"],
            "Intenções": "Bruno Souza",
            "Ceruferários (Entrada / Evangelho)": [
                "Carla Dias", "Diego Lima", "Ana Clara", "Beatriz Nunes",
            ],
            "Credência": ["Ana Clara", "Bruno Souza"],
            "Portador da comunhão": ["Carla Dias", "Diego Lima", "Beatriz Nunes"],
            "Ofertório": ["Diego Lima", "Ana Clara"],
        },
    }


def texto_da_linha(linha: cg._LinhaCard) -> str:
    return "".join(seg[0] for seg in linha.segmentos)


def linhas_da_funcao(linhas: list[cg._LinhaCard], funcao: str) -> list[cg._LinhaCard]:
    """Retorna as linhas (principal + continuações) de uma função no layout."""
    resultado: list[cg._LinhaCard] = []
    dentro = False
    for linha in linhas:
        if linha.divisor or not linha.segmentos:
            if dentro:
                break
            continue
        primeiro = linha.segmentos[0]
        if primeiro[0].startswith(funcao + ":"):
            dentro = True
            resultado.append(linha)
            if len(linha.segmentos) > 1 and not texto_da_linha(linha).rstrip().endswith("/"):
                break
        elif dentro and primeiro[1] == "regular":
            resultado.append(linha)
        elif dentro:
            break
    return resultado


class TestFundosPadrao(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.pasta = Path(self._tmp.name) / "fundos"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_gera_fundos_padrao_1080_incluindo_quatro_cores_liturgicas(self) -> None:
        import liturgia

        self.pasta.mkdir(parents=True)
        (self.pasta / "leiame.txt").write_text("não é imagem", encoding="utf-8")

        caminhos = cg.gerar_fundos_padrao(self.pasta)

        self.assertEqual(
            [p.name for p in caminhos], [nome for nome, _ in cg.FUNDOS_PADRAO]
        )
        self.assertGreaterEqual(len(caminhos), 4)
        nomes = {p.name for p in caminhos}
        for cor, arquivo in liturgia.FUNDO_POR_COR.items():
            self.assertIn(arquivo, nomes, f"falta o fundo da cor {cor}")
        for caminho in caminhos:
            self.assertTrue(caminho.is_file())
            with Image.open(caminho) as imagem:
                self.assertEqual(imagem.format, "PNG")
                self.assertEqual(imagem.size, (1080, 1080))
                self.assertEqual(imagem.mode, "RGB")
                desvio = ImageStat.Stat(imagem.convert("L")).stddev[0]
                self.assertGreater(desvio, 3, f"{caminho.name} parece uma cor sólida")

    def test_nao_sobrescreve_imagem_do_usuario_e_gera_os_padroes_que_faltam(self) -> None:
        self.pasta.mkdir(parents=True)
        foto = self.pasta / "minha_foto.jpg"
        Image.new("RGB", (80, 80), (120, 30, 30)).save(foto)
        # Um fundo padrão já existente (customizado) não pode ser sobrescrito.
        verde = self.pasta / "verde_tempo_comum.png"
        Image.new("RGB", (40, 40), (1, 2, 3)).save(verde)

        with mock.patch.object(
            cg, "_fundo_verde_tempo_comum", side_effect=AssertionError("não deveria regerar")
        ):
            caminhos = cg.gerar_fundos_padrao(self.pasta)

        nomes = {p.name for p in caminhos}
        self.assertIn(foto.name, nomes)
        for nome, _ in cg.FUNDOS_PADRAO:
            self.assertIn(nome, nomes)
        with Image.open(verde) as imagem:
            self.assertEqual(imagem.getpixel((0, 0)), (1, 2, 3))
        self.assertTrue(foto.is_file())

    def test_forcar_regenera_padroes_e_preserva_extras(self) -> None:
        cg.gerar_fundos_padrao(self.pasta)
        extra = self.pasta / "foto_extra.png"
        Image.new("RGB", (40, 40), (10, 120, 60)).save(extra)

        original = cg._fundo_azul_mariano
        with mock.patch.object(cg, "_fundo_azul_mariano", side_effect=original) as gerador:
            caminhos = cg.gerar_fundos_padrao(self.pasta, forcar=True)
            self.assertEqual(gerador.call_count, 1)

        total_padroes = len(cg.FUNDOS_PADRAO)
        self.assertEqual(len(caminhos), total_padroes + 1)
        self.assertEqual(
            [p.name for p in caminhos[:total_padroes]],
            [nome for nome, _ in cg.FUNDOS_PADRAO],
        )
        self.assertEqual(caminhos[total_padroes].name, "foto_extra.png")
        self.assertTrue(extra.is_file())

    def test_pasta_padrao_do_projeto(self) -> None:
        import liturgia

        self.assertEqual(cg.PASTA_FUNDOS, Path(cg.__file__).resolve().parent / "fundos")
        self.assertEqual(cg.TAMANHO_CARD, 1080)
        self.assertEqual(len(cg.FUNCOES_LITURGICAS), 9)
        self.assertEqual(len(cg.FUNCOES_EXTRAS_SOLENE), 6)
        self.assertEqual(len(cg.FUNCOES_MISSA_SOLENE), 15)
        self.assertEqual(
            [nome for nome, _ in cg.FUNDOS_PADRAO[:4]],
            [
                liturgia.FUNDO_POR_COR[cor]
                for cor in (
                    liturgia.COR_VERDE,
                    liturgia.COR_ROXO,
                    liturgia.COR_BRANCO_DOURADO,
                    liturgia.COR_VERMELHO,
                )
            ],
        )


class TestMissaSolene(unittest.TestCase):
    def test_quinze_funcoes_em_ordem_quando_marcada_como_solene(self) -> None:
        dados = dados_exemplo()
        dados["funcoes"]["Turiferário"] = "Ana Clara"
        dados["funcoes"]["Naveteiro"] = ["Bruno Souza"]
        dados["funcoes"]["2º Librífero"] = "Carla Dias"
        dados["funcoes"]["Báculo"] = "Diego Lima"
        dados["funcoes"]["Mitra"] = ["Beatriz Nunes"]
        dados["funcoes"]["Cerimoniário"] = ["Ana Clara", "Carla Dias"]
        dados["missa_solene"] = True

        conteudo = cg._preparar_conteudo(dados)
        self.assertEqual(
            [nome for nome, _ in conteudo.funcoes], list(cg.FUNCOES_MISSA_SOLENE)
        )
        self.assertEqual(len(conteudo.funcoes), 15)
        por_nome = dict(conteudo.funcoes)
        self.assertEqual(por_nome["Turiferário"], ("Ana Clara",))
        self.assertEqual(por_nome["Mitra"], ("Beatriz Nunes",))
        self.assertEqual(por_nome["Cerimoniário"], ("Ana Clara", "Carla Dias"))

    def test_detecta_solene_automaticamente_e_omite_funcoes_vazias(self) -> None:
        conteudo = cg._preparar_conteudo(
            {"funcoes": {"Cruciferário": "Ana", "Turiferário": "Bia", "2º Librífero": "Caio"}}
        )
        self.assertEqual(
            [nome for nome, _ in conteudo.funcoes],
            ["Cruciferário", "Turiferário", "2º Librífero"],
        )
        por_nome = dict(conteudo.funcoes)
        self.assertEqual(por_nome["Turiferário"], ("Bia",))
        self.assertEqual(por_nome["2º Librífero"], ("Caio",))
        self.assertEqual(por_nome["Cruciferário"], ("Ana",))
        for vazia in ("Procissão", "Librífero", "Naveteiro", "Cerimoniário"):
            self.assertNotIn(vazia, por_nome)

    def test_parametro_solene_false_ignora_extras_e_omite_vazias(self) -> None:
        conteudo = cg._preparar_conteudo(
            {"missa_solene": True, "funcoes": {"Cruciferário": "Ana", "Turiferário": "Bia"}},
            solene=False,
        )
        self.assertEqual(conteudo.funcoes, (("Cruciferário", ("Ana",)),))
        self.assertNotIn("Turiferário", dict(conteudo.funcoes))

    def test_layout_solene_compacta_espacamento_e_cabe_sem_cortar(self) -> None:
        nomes = ["Ana Clara de Souza", "Bruno Henrique Lima"]
        dados = {
            "data_missa": "2026-01-18",
            "dia_semana": "Domingo",
            "capela": "Capela São José",
            "responsaveis": "Maria Clara e João Pedro",
            "funcoes": {funcao: list(nomes) for funcao in cg.FUNCOES_MISSA_SOLENE},
            "missa_solene": True,
        }
        conteudo = cg._preparar_conteudo(dados)
        fator = cg._fator_espacamento(conteudo)
        self.assertLess(fator, 1.0)
        self.assertGreaterEqual(fator, 0.42)

        linhas_38, altura_38, _ = cg._montar_layout(conteudo, 38, 1.0)
        linhas_compacto, altura_compacto, _ = cg._montar_layout(conteudo, 38, 1.0, 0.5)
        self.assertGreater(altura_38, altura_compacto)
        self.assertEqual(sum(1 for linha in linhas_38 if linha.divisor), 1)

        linhas, altura = cg._calcular_layout(conteudo, 38)
        self.assertLessEqual(altura, cg.ALTURA_DISPONIVEL + 0.5)
        for linha in linhas:
            if linha.segmentos:
                largura = sum(
                    cg._carregar_fonte(tam, tipo).getlength(txt)
                    for txt, tipo, tam in linha.segmentos
                )
                self.assertLessEqual(largura, cg.LARGURA_CONTEUDO + 0.5)
                if linha.alinhamento == "esquerda":
                    self.assertLessEqual(linha.x + largura, cg.TAMANHO_CARD - cg.MARGEM_X + 0.5)

        texto_total = " ".join(texto_da_linha(linha) for linha in linhas if linha.segmentos)
        for funcao in cg.FUNCOES_MISSA_SOLENE:
            self.assertIn(f"{funcao}:", texto_total)
        for nome in ("Ana Clara de Souza", "Bruno Henrique Lima"):
            self.assertEqual(texto_total.count(nome), 15, nome)
        self.assertNotIn("Ana Clara de Souza de Souza", texto_total)

    def test_card_solene_gera_png_1080(self) -> None:
        dados = dados_exemplo()
        dados["missa_solene"] = True
        dados["funcoes"].update(
            {
                "Turiferário": "Ana Clara",
                "Naveteiro": "Bruno Souza",
                "2º Librífero": "Carla Dias",
                "Báculo": "Diego Lima",
                "Mitra": "Beatriz Nunes",
                "Cerimoniário": ["Ana Clara", "Diego Lima"],
            }
        )
        with tempfile.TemporaryDirectory() as tmp:
            fundos = cg.gerar_fundos_padrao(Path(tmp) / "fundos")
            img, png = cg.gerar_imagem_escala(dados, fundos[3], cor_texto="branco")
        self.assertEqual(img.size, (1080, 1080))
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))


class TestConteudo(unittest.TestCase):
    def test_nome_curto_mostra_primeiro_segundo_e_ultimo_sobrenome(self) -> None:
        self.assertEqual(
            cg.nome_curto_escala("Alana Camile Soares"),
            "Alana Camile Soares",
        )
        self.assertEqual(
            cg.nome_curto_escala("Amanda Maria Nuscitelli Gaça"),
            "Amanda Maria Gaça",
        )
        self.assertEqual(
            cg.nome_curto_escala("Ana Luiza Leal Kotchi"), "Ana Luiza Kotchi"
        )
        self.assertEqual(
            cg.nome_curto_escala("Ana Luiza Ribeiro Nichetti"),
            "Ana Luiza Nichetti",
        )
        self.assertEqual(
            cg.nome_curto_escala("Emanuella Machado Teixeira"),
            "Emanuella Machado Teixeira",
        )
        self.assertEqual(
            cg.nome_curto_escala("Enzo Vaz Bonfim"), "Enzo Vaz Bonfim"
        )
        self.assertEqual(
            cg.nome_curto_escala("Gabriele Moreira Santos da Silva"),
            "Gabriele Moreira da Silva",
        )
        # Nomes já curtos ou com partícula no segundo nome são preservados.
        self.assertEqual(cg.nome_curto_escala("Ana Silva"), "Ana Silva")
        self.assertEqual(cg.nome_curto_escala("José da Silva"), "José da Silva")
        self.assertEqual(
            cg.nome_curto_escala("Maria das Graças Oliveira"),
            "Maria das Graças Oliveira",
        )
        self.assertEqual(cg.nome_curto_escala("  Ana   Clara  "), "Ana Clara")
        self.assertEqual(cg.nome_curto_escala(None), "")
        # O card e o texto do WhatsApp usam o nome reduzido.
        conteudo = cg._preparar_conteudo(
            {
                "funcoes": {
                    "Cruciferário": "Amanda Maria Nuscitelli Gaça",
                    "Librífero": "Gabriele Moreira Santos da Silva / Enzo Vaz Bonfim",
                }
            }
        )
        por_funcao = dict(conteudo.funcoes)
        self.assertEqual(por_funcao["Cruciferário"], ("Amanda Maria Gaça",))
        self.assertEqual(
            por_funcao["Librífero"],
            ("Gabriele Moreira da Silva", "Enzo Vaz Bonfim"),
        )

    def test_diferencia_nomes_com_mesma_abreviacao(self) -> None:
        self.assertEqual(
            cg.nomes_curto_escala(
                [
                    "Ana Luiza Leal Kotchi",
                    "Ana Luiza Ribeiro Nichetti",
                    "Ana Clara",
                ]
            ),
            ["Ana Luiza Kotchi", "Ana Luiza Nichetti", "Ana Clara"],
        )
        # Repetir a mesma pessoa não muda o rótulo; o mesmo vale para o
        # conjunto com apenas um dos nomes.
        self.assertEqual(
            cg.nomes_curto_escala(
                ["Ana Luiza Leal Kotchi", "Ana Luiza Leal Kotchi"]
            ),
            ["Ana Luiza Kotchi", "Ana Luiza Kotchi"],
        )
        self.assertEqual(
            cg.nomes_curto_escala(["Ana Luiza Leal Kotchi"]),
            ["Ana Luiza Kotchi"],
        )
        # Colisão mesmo com o último sobrenome: mostra o nome completo.
        self.assertEqual(
            cg.nomes_curto_escala(
                [
                    "Ana Luiza Leal Kotchi",
                    "Ana Luiza Maria Kotchi",
                    "Ana Luiza Ribeiro Nichetti",
                ]
            ),
            [
                "Ana Luiza Leal Kotchi",
                "Ana Luiza Maria Kotchi",
                "Ana Luiza Nichetti",
            ],
        )
        # O card e o texto do WhatsApp recebem os rótulos distintos.
        conteudo = cg._preparar_conteudo(
            {
                "funcoes": {
                    "Cerimoniário": (
                        "Ana Luiza Leal Kotchi / Ana Luiza Ribeiro Nichetti"
                    ),
                    "Cruciferário": "Ana Luiza Leal Kotchi",
                }
            }
        )
        por_funcao = dict(conteudo.funcoes)
        self.assertEqual(
            por_funcao["Cerimoniário"],
            (
                "Ana Luiza Kotchi",
                "Ana Luiza Nichetti",
            ),
        )
        self.assertEqual(por_funcao["Cruciferário"], ("Ana Luiza Kotchi",))
        # Se a abreviação ainda colidir (mesmo último sobrenome), usa o nome
        # completo para as duas pessoas.
        conteudo = cg._preparar_conteudo(
            {
                "funcoes": {
                    "Intenções": (
                        "Ana Luiza Leal Kotchi / Ana Luiza Maria Kotchi"
                    ),
                }
            }
        )
        por_funcao = dict(conteudo.funcoes)
        self.assertEqual(
            por_funcao["Intenções"],
            ("Ana Luiza Leal Kotchi", "Ana Luiza Maria Kotchi"),
        )

    def test_cabecalho_responsaveis_e_nove_funcoes_em_ordem(self) -> None:
        conteudo = cg._preparar_conteudo(dados_exemplo())
        self.assertEqual(conteudo.cabecalho, "18/01 - Domingo Capela São José")
        self.assertEqual(conteudo.responsaveis, "Maria Clara e João Pedro")
        self.assertEqual(
            [nome for nome, _ in conteudo.funcoes], list(cg.FUNCOES_LITURGICAS)
        )
        self.assertEqual(conteudo.funcoes[0], ("Procissão", ("Ana Clara", "Bruno Souza")))
        self.assertEqual(conteudo.funcoes[1], ("Cruciferário", ("Carla Dias",)))
        self.assertEqual(conteudo.funcoes[5][1], ("Carla Dias", "Diego Lima", "Ana Clara", "Beatriz Nunes"))
        self.assertEqual(conteudo.funcoes[6], ("Credência", ("Ana Clara", "Bruno Souza")))

    def test_date_calcula_dia_semana_e_aceita_funcoes_json(self) -> None:
        conteudo = cg._preparar_conteudo(
            {
                "data_missa": date(2026, 1, 18),
                "capela": "Matriz",
                "funcoes_json": '{"cruz": "Ana", "Librífero": "Bia / Caio"}',
            }
        )
        self.assertEqual(conteudo.cabecalho, "18/01 - Domingo Matriz")
        self.assertEqual(conteudo.responsaveis, "—")
        self.assertEqual(
            conteudo.funcoes,
            (("Cruciferário", ("Ana",)), ("Librífero", ("Bia", "Caio"))),
        )
        self.assertNotIn("Procissão", dict(conteudo.funcoes))

    def test_chaves_tolerantes_e_funcoes_extras_ignoradas(self) -> None:
        conteudo = cg._preparar_conteudo(
            {
                "data_missa": "18/01/2026",
                "funcoes": {
                    "velas (entrada/evangelho)": "Ana / Bia",
                    "PORTADOR DA COMUNHAO": ["Caio"],
                    "Intencoes": "Davi",
                    "Ofertorio": "  ",
                    "Função Extra": "Igor",
                },
            }
        )
        por_nome = dict(conteudo.funcoes)
        self.assertEqual(por_nome["Ceruferários (Entrada / Evangelho)"], ("Ana", "Bia"))
        self.assertEqual(por_nome["Portador da comunhão"], ("Caio",))
        self.assertEqual(por_nome["Intenções"], ("Davi",))
        self.assertNotIn("Ofertório", por_nome)  # função vazia não aparece
        self.assertNotIn("Função Extra", por_nome)
        self.assertEqual(conteudo.cabecalho, "18/01 - Domingo")

    def test_credencia_substitui_servir_e_aceita_chave_antiga(self) -> None:
        nomes_funcoes = list(cg.FUNCOES_LITURGICAS)
        self.assertIn("Credência", nomes_funcoes)
        self.assertNotIn("Servir", nomes_funcoes)
        self.assertEqual(nomes_funcoes[6], "Credência")

        conteudo = cg._preparar_conteudo({"funcoes": {"credência": "Ana / Bia"}})
        por_nome = dict(conteudo.funcoes)
        self.assertEqual(por_nome["Credência"], ("Ana", "Bia"))

        # Escalas antigas gravadas com "Servir" continuam funcionando e são
        # exibidas como "Credência" (inclusive no texto da chamada).
        antigo = cg._preparar_conteudo({"funcoes": {"Servir": "Caio / Davi"}})
        self.assertEqual(dict(antigo.funcoes)["Credência"], ("Caio", "Davi"))
        self.assertEqual(cg.nome_funcao_exibicao("Servir"), "Credência")
        self.assertEqual(cg.nome_funcao_exibicao("Credência"), "Credência")
        self.assertEqual(cg.nome_funcao_exibicao("Cruciferário"), "Cruciferário")
        # Nomes antigos de funções renomeadas continuam sendo exibidos com o
        # nome atual (inclusive em escalas já salvas no banco).
        self.assertEqual(
            cg.nome_funcao_exibicao("Cruz"), "Cruciferário"
        )
        self.assertEqual(
            cg.nome_funcao_exibicao("Velas (Entrada / Evangelho)"),
            "Ceruferários (Entrada / Evangelho)",
        )
        self.assertEqual(cg.nome_funcao_exibicao("Turíbulo"), "Turiferário")
        self.assertEqual(cg.nome_funcao_exibicao("Naveta"), "Naveteiro")
        self.assertEqual(cg.nome_funcao_exibicao("Missal"), "Librífero")
        self.assertEqual(cg.nome_funcao_exibicao("2º Missal"), "2º Librífero")
        antigos = cg._preparar_conteudo(
            {
                "funcoes": {
                    "Cruz": "Ana",
                    "Velas (Entrada / Evangelho)": "Bia / Caio",
                    "Turíbulo": "Davi",
                    "Naveta": "Eva",
                    "Missal": "Fábio",
                    "2º Missal": "Gabi",
                }
            }
        )
        antigos_por_nome = dict(antigos.funcoes)
        self.assertEqual(antigos_por_nome["Cruciferário"], ("Ana",))
        self.assertEqual(
            antigos_por_nome["Ceruferários (Entrada / Evangelho)"],
            ("Bia", "Caio"),
        )
        self.assertEqual(antigos_por_nome["Turiferário"], ("Davi",))
        self.assertEqual(antigos_por_nome["Naveteiro"], ("Eva",))
        self.assertEqual(antigos_por_nome["Librífero"], ("Fábio",))
        self.assertEqual(antigos_por_nome["2º Librífero"], ("Gabi",))

    def test_responsaveis_em_lista_e_data_curta(self) -> None:
        conteudo = cg._preparar_conteudo(
            {"data_missa": "18/01", "dia_semana": "Domingo", "capela": "Matriz",
             "responsaveis": ["Maria", "João"]}
        )
        self.assertEqual(conteudo.cabecalho, "18/01 - Domingo Matriz")
        self.assertEqual(conteudo.responsaveis, "Maria, João")

    def test_funcoes_ausentes_nao_aparecem_no_card(self) -> None:
        conteudo = cg._preparar_conteudo({})
        self.assertEqual(conteudo.cabecalho, "")
        self.assertEqual(conteudo.funcoes, ())

    def test_apenas_funcoes_com_coroinhas_aparecem_no_layout(self) -> None:
        conteudo = cg._preparar_conteudo(
            {
                "data_missa": "29/12/2026",
                "dia_semana": "Terça",
                "capela": "Capela São Sebastião",
                "responsaveis": "Equipe",
                "funcoes": {
                    "Cruciferário": "Ana Clara",
                    "Intenções": "  ",  # vazia: não deve aparecer
                    "Credência": ["Bruno Souza"],
                    "Ofertório": [],
                },
            }
        )
        self.assertEqual(
            [nome for nome, _ in conteudo.funcoes],
            ["Cruciferário", "Credência"],
        )
        linhas, _, _ = cg._montar_layout(conteudo, 38, 1.0)
        texto = " ".join(texto_da_linha(linha) for linha in linhas if linha.segmentos)
        self.assertIn("Cruciferário:", texto)
        self.assertIn("Credência:", texto)
        self.assertNotIn("Intenções", texto)
        self.assertNotIn("Ofertório", texto)
        self.assertNotIn(" —", texto)


class TestLayout(unittest.TestCase):
    def test_quebra_automatica_com_quatro_nomes(self) -> None:
        conteudo = cg._preparar_conteudo(dados_exemplo())
        linhas, altura, largura_max = cg._montar_layout(conteudo, 38, 1.0)

        self.assertLessEqual(largura_max, cg.LARGURA_CONTEUDO)
        self.assertGreater(altura, 0)
        # Na arte real a fonte diminui automaticamente (escala) até tudo caber;
        # a altura final depende da fonte disponível (DejaVu empacotada é mais larga).
        _, altura_ajustada = cg._calcular_layout(conteudo, 38)
        self.assertLessEqual(altura_ajustada, cg.ALTURA_DISPONIVEL + 0.5)

        velas = linhas_da_funcao(linhas, "Ceruferários (Entrada / Evangelho)")
        self.assertGreaterEqual(len(velas), 2)  # quebrou em várias linhas
        texto_velas = " ".join(texto_da_linha(linha) for linha in velas)
        for nome in ("Carla Dias", "Diego Lima", "Ana Clara", "Beatriz Nunes"):
            self.assertIn(nome, texto_velas)
        # 1 barra do próprio rótulo "(Entrada / Evangelho)" + 3 separadores entre os 4 nomes
        self.assertEqual(texto_velas.count("/"), 4)
        self.assertIn("Ceruferários (Entrada / Evangelho):", texto_velas)
        for linha in velas:
            largura = sum(
                cg._carregar_fonte(tam, tipo).getlength(txt)
                for txt, tipo, tam in linha.segmentos
            )
            self.assertLessEqual(linha.x + largura, cg.TAMANHO_CARD - cg.MARGEM_X + 0.5)

        # Se o rótulo ocupa até 60% da largura, as continuações ficam recuadas
        # até o início dos nomes; se for mais largo que isso (ex.: fonte DejaVu
        # empacotada), o rótulo fica sozinho e os nomes vêm abaixo na margem.
        prefixo = (
            cg._carregar_fonte(38, "negrito").getlength("Ceruferários (Entrada / Evangelho):")
            + cg._carregar_fonte(38, "regular").getlength(" ")
        )
        if prefixo <= cg.LARGURA_CONTEUDO * 0.60:
            for continuacao in velas[1:]:
                self.assertGreater(continuacao.x, cg.MARGEM_X)
                self.assertAlmostEqual(continuacao.x, cg.MARGEM_X + prefixo, delta=15)
        else:
            self.assertEqual(texto_da_linha(velas[0]), "Ceruferários (Entrada / Evangelho):")
            for continuacao in velas[1:]:
                self.assertEqual(continuacao.x, cg.MARGEM_X)

        # Função que cabe em uma linha continua em uma linha só
        cruz = linhas_da_funcao(linhas, "Cruciferário")
        self.assertEqual(len(cruz), 1)
        self.assertEqual(texto_da_linha(cruz[0]), "Cruciferário: Carla Dias")

    def test_cabecalho_e_responsaveis_centralizados(self) -> None:
        linhas, _, _ = cg._montar_layout(cg._preparar_conteudo(dados_exemplo()), 38, 1.0)
        cabecalho = [linha for linha in linhas if linha.segmentos and linha.alinhamento == "centro"]
        # O título pode quebrar em 1 ou mais linhas conforme a fonte (a DejaVu
        # empacotada é mais larga que a Segoe UI/Georgia do Windows).
        indice_resp = next(
            i for i, linha in enumerate(cabecalho)
            if texto_da_linha(linha).startswith("Responsáveis da Equipe:")
        )
        titulo = cabecalho[:indice_resp]
        self.assertGreaterEqual(len(titulo), 1)
        self.assertEqual(
            " ".join(texto_da_linha(linha) for linha in titulo),
            "18/01 - Domingo Capela São José",
        )
        for linha in titulo:
            self.assertEqual(linha.segmentos[0][1], "titulo")
        self.assertEqual(len(cabecalho), indice_resp + 1)  # responsáveis é a última linha centralizada
        responsaveis = cabecalho[indice_resp]
        self.assertEqual(
            texto_da_linha(responsaveis), "Responsáveis da Equipe: Maria Clara e João Pedro"
        )
        self.assertEqual(responsaveis.segmentos[0][1], "negrito")
        self.assertEqual(responsaveis.segmentos[1][1], "regular")
        self.assertTrue(any(linha.divisor for linha in linhas))
        rotulos = [
            texto_da_linha(linha)
            for linha in linhas
            if linha.segmentos and linha.segmentos[0][1] == "negrito"
            and not linha.alinhamento == "centro"
        ]
        self.assertEqual(len(rotulos), 9)
        for rotulo, funcao in zip(rotulos, cg.FUNCOES_LITURGICAS):
            self.assertTrue(rotulo.startswith(funcao + ":"))

    def test_rotulo_longo_fica_sozinho_e_nomes_vem_abaixo(self) -> None:
        conteudo = cg._preparar_conteudo(dados_exemplo())
        linhas, _, largura_max = cg._montar_layout(conteudo, 44, 1.0)
        self.assertLessEqual(largura_max, cg.LARGURA_CONTEUDO + 0.5)
        velas = linhas_da_funcao(linhas, "Ceruferários (Entrada / Evangelho)")
        self.assertGreaterEqual(len(velas), 3)
        self.assertEqual(texto_da_linha(velas[0]), "Ceruferários (Entrada / Evangelho):")
        for continuacao in velas[1:]:
            self.assertEqual(continuacao.x, cg.MARGEM_X)
        texto = " ".join(texto_da_linha(linha) for linha in velas)
        for nome in ("Carla Dias", "Diego Lima", "Ana Clara", "Beatriz Nunes"):
            self.assertIn(nome, texto)

    def test_muitos_nomes_reduz_fonte_e_nada_e_cortado(self) -> None:
        longos = ["Ana Clara de Souza", "Bruno Henrique Lima", "Carla Dias Ferreira", "Diego Santos"]
        conteudo = cg._preparar_conteudo(
            {
                "data_missa": "2026-01-18",
                "dia_semana": "Domingo",
                "capela": "Capela São José",
                "responsaveis": "Maria Clara e João Pedro",
                "funcoes": {funcao: list(longos) for funcao in cg.FUNCOES_LITURGICAS},
            }
        )
        linhas_sem_ajuste, altura_sem_ajuste, _ = cg._montar_layout(conteudo, 38, 1.0)
        self.assertGreater(altura_sem_ajuste, cg.ALTURA_DISPONIVEL)

        linhas, altura = cg._calcular_layout(conteudo, 38)
        self.assertLessEqual(altura, cg.ALTURA_DISPONIVEL + 0.5)
        for linha in linhas:
            if linha.segmentos:
                largura = sum(
                    cg._carregar_fonte(tam, tipo).getlength(txt)
                    for txt, tipo, tam in linha.segmentos
                )
                self.assertLessEqual(largura, cg.LARGURA_CONTEUDO + 0.5)
                if linha.alinhamento == "esquerda":
                    self.assertLessEqual(linha.x + largura, cg.TAMANHO_CARD - cg.MARGEM_X + 0.5)

        texto_total = " ".join(texto_da_linha(linha) for linha in linhas if linha.segmentos)
        for nome in (
            "Ana Clara de Souza",
            "Bruno Henrique Lima",
            "Carla Dias Ferreira",
            "Diego Santos",
        ):
            self.assertEqual(texto_total.count(nome), 9, nome)
        self.assertNotIn("Ana Clara de Souza de Souza", texto_total)
        self.assertNotIn("Bruno Henrique Lima Lima", texto_total)
        self.assertLess(len(linhas), len(linhas_sem_ajuste) + 20)


class TestGerarImagemEscala(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory()
        cls.raiz = Path(cls._tmp.name)
        cls.fundos = cg.gerar_fundos_padrao(cls.raiz / "fundos")
        cls.fundo_solido = cg.Image.new("RGB", (1080, 1080), (200, 120, 60))
        cls.caminho_solido = cls.raiz / "solido.png"
        cls.fundo_solido.save(cls.caminho_solido)

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    def test_retorna_imagem_1080_e_bytes_png(self) -> None:
        img, png = cg.gerar_imagem_escala(dados_exemplo(), self.fundos[0])
        self.assertIsInstance(img, Image.Image)
        self.assertEqual(img.size, (1080, 1080))
        self.assertEqual(img.mode, "RGB")
        self.assertIsInstance(png, bytes)
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
        with Image.open(io.BytesIO(png)) as decodificada:
            self.assertEqual(decodificada.format, "PNG")
            self.assertEqual(decodificada.size, (1080, 1080))
            self.assertEqual(decodificada.convert("RGB").tobytes(), img.tobytes())

    def test_redimensiona_e_corta_fundo_para_1080(self) -> None:
        for tamanho in ((600, 1200), (1200, 600), (800, 800)):
            caminho = self.raiz / f"fundo_{tamanho[0]}x{tamanho[1]}.png"
            Image.new("RGB", tamanho, (90, 140, 190)).save(caminho)
            img, _ = cg.gerar_imagem_escala({"capela": "Matriz"}, caminho)
            self.assertEqual(img.size, (1080, 1080))
            self.assertEqual(img.mode, "RGB")

    def test_corte_centralizado_de_fundo_largo(self) -> None:
        largo = Image.new("RGB", (400, 200), (200, 30, 30))
        largo.paste((30, 30, 200), (200, 0, 400, 200))
        caminho = self.raiz / "largo.png"
        largo.save(caminho)
        img, _ = cg.gerar_imagem_escala({"capela": "Matriz"}, caminho, opacidade_pelicula=0)
        self.assertEqual(img.getpixel((50, 540)), (200, 30, 30))
        self.assertEqual(img.getpixel((1030, 540)), (30, 30, 200))

    def test_pelicula_branca_com_texto_escuro(self) -> None:
        img, _ = cg.gerar_imagem_escala(
            dados_exemplo(), self.caminho_solido, opacidade_pelicula=0.45, cor_texto="preto"
        )
        r, g, b = img.getpixel((5, 5))
        self.assertAlmostEqual(r, round(200 * 0.55 + 255 * 0.45), delta=2)
        self.assertAlmostEqual(g, round(120 * 0.55 + 255 * 0.45), delta=2)
        self.assertAlmostEqual(b, round(60 * 0.55 + 255 * 0.45), delta=2)

    def test_pelicula_escura_com_texto_branco(self) -> None:
        img, _ = cg.gerar_imagem_escala(
            dados_exemplo(), self.caminho_solido, opacidade_pelicula=0.45, cor_texto="branco"
        )
        r, g, b = img.getpixel((5, 5))
        self.assertAlmostEqual(r, round(200 * 0.55 + 16 * 0.45), delta=2)
        self.assertAlmostEqual(g, round(120 * 0.55 + 18 * 0.45), delta=2)
        self.assertAlmostEqual(b, round(60 * 0.55 + 24 * 0.45), delta=2)

    def test_opacidade_zero_e_um(self) -> None:
        img0, _ = cg.gerar_imagem_escala(
            {"capela": "Matriz"}, self.caminho_solido, opacidade_pelicula=0.0, cor_texto="preto"
        )
        self.assertEqual(img0.getpixel((5, 5)), (200, 120, 60))

        img1, _ = cg.gerar_imagem_escala(
            {"capela": "Matriz"}, self.caminho_solido, opacidade_pelicula=1.0, cor_texto="preto"
        )
        self.assertEqual(img1.getpixel((5, 5)), (255, 255, 255))
        img1b, _ = cg.gerar_imagem_escala(
            {"capela": "Matriz"}, self.caminho_solido, opacidade_pelicula=1.0, cor_texto="branco"
        )
        self.assertEqual(img1b.getpixel((5, 5)), (16, 18, 24))

    def test_pelicula_depende_da_luminancia_da_cor(self) -> None:
        escuro, _ = cg.gerar_imagem_escala(
            dados_exemplo(), self.caminho_solido, opacidade_pelicula=0.5, cor_texto="azul-marinho"
        )
        claro, _ = cg.gerar_imagem_escala(
            dados_exemplo(), self.caminho_solido, opacidade_pelicula=0.5, cor_texto="#f5f5f5"
        )
        self.assertGreater(sum(escuro.getpixel((5, 5))), sum((200, 120, 60)))  # película branca
        self.assertLess(sum(claro.getpixel((5, 5))), sum((200, 120, 60)))     # película escura

    def test_aceita_nome_do_fundo_em_fundos_e_funcoes_json(self) -> None:
        dados = {
            "data_missa": "2026-01-18", "dia_semana": "Domingo", "capela": "Matriz",
            "responsaveis": "Equipe",
            "funcoes_json": '{"Cruciferário": "Ana", "Ceruferários (Entrada / Evangelho)": "Bia / Caio"}',
        }
        with mock.patch.object(cg, "PASTA_FUNDOS", self.raiz / "fundos"):
            img, png = cg.gerar_imagem_escala(dados, "azul_mariano.png", cor_texto="branco")
        self.assertEqual(img.size, (1080, 1080))
        self.assertTrue(png.startswith(b"\x89PNG"))

    def test_gera_fundos_automaticamente_quando_caminho_none(self) -> None:
        nova_pasta = self.raiz / "fundos_auto"
        self.assertFalse(nova_pasta.exists())
        with mock.patch.object(cg, "PASTA_FUNDOS", nova_pasta):
            img, _ = cg.gerar_imagem_escala(dados_exemplo(), None)
        self.assertEqual(img.size, (1080, 1080))
        self.assertEqual(
            len(list(nova_pasta.glob("*.png"))), len(cg.FUNDOS_PADRAO)
        )

    def test_aceita_objeto_image_e_caminho_como_path(self) -> None:
        img, _ = cg.gerar_imagem_escala({"capela": "Matriz"}, Image.new("RGB", (300, 300), (10, 80, 40)), opacidade_pelicula=0)
        self.assertEqual(img.getpixel((5, 5)), (10, 80, 40))
        img2, _ = cg.gerar_imagem_escala({"capela": "Matriz"}, Path(self.caminho_solido), opacidade_pelicula=0)
        self.assertEqual(img2.getpixel((5, 5)), (200, 120, 60))

    def test_validacoes(self) -> None:
        with self.assertRaises(TypeError):
            cg.gerar_imagem_escala(["não", "é", "dict"], self.caminho_solido)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            cg.gerar_imagem_escala(dados_exemplo(), self.caminho_solido, tamanho_fonte=0)
        with self.assertRaises(ValueError):
            cg.gerar_imagem_escala(dados_exemplo(), self.caminho_solido, tamanho_fonte="abc")  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            cg.gerar_imagem_escala(dados_exemplo(), self.caminho_solido, cor_texto="rosa-neon")
        with self.assertRaises(ValueError):
            cg.gerar_imagem_escala(dados_exemplo(), self.caminho_solido, cor_texto="#12345")
        with self.assertRaises(ValueError):
            cg.gerar_imagem_escala(dados_exemplo(), self.caminho_solido, opacidade_pelicula="muita")
        with self.assertRaises(FileNotFoundError):
            cg.gerar_imagem_escala(dados_exemplo(), self.raiz / "nao_existe.png")

    def test_card_com_muitos_nomes_e_gerado_normalmente(self) -> None:
        longos = ["Ana Clara de Souza", "Bruno Henrique Lima", "Carla Dias Ferreira", "Diego Santos"]
        dados = dados_exemplo()
        dados["funcoes"] = {funcao: list(longos) for funcao in cg.FUNCOES_LITURGICAS}
        img, png = cg.gerar_imagem_escala(dados, self.fundos[2], cor_texto="branco")
        self.assertEqual(img.size, (1080, 1080))
        self.assertTrue(png.startswith(b"\x89PNG"))
        r, g, b = img.getpixel((5, 5))
        self.assertLess(sum((r, g, b)), 3 * 200)  # película escura aplicada


if __name__ == "__main__":
    unittest.main(verbosity=2)
