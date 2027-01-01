# -*- coding: utf-8 -*-
"""Testes do pôster "Equipe Destaque do Mês" e dos helpers da interface."""

from __future__ import annotations

import hashlib
import io
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageStat

import app
import card_generator as cg


def _foto_bytes(cor: tuple[int, int, int] = (40, 90, 160)) -> bytes:
    imagem = Image.new("RGB", (320, 420), cor)
    buffer = io.BytesIO()
    imagem.save(buffer, format="JPEG")
    return buffer.getvalue()


class TestPosterDestaquesMes(unittest.TestCase):
    def test_grade_dinamica_e_diametros_por_quantidade(self) -> None:
        self.assertEqual(cg._grade_destaques(1)[0], (1,))
        self.assertEqual(cg._grade_destaques(2)[0], (2,))
        self.assertEqual(cg._grade_destaques(3)[0], (3,))
        self.assertEqual(cg._grade_destaques(4)[0], (2, 2))
        self.assertEqual(cg._grade_destaques(5)[0], (3, 2))
        self.assertEqual(cg._grade_destaques(6)[0], (3, 3))
        diametros = [cg._grade_destaques(q)[1] for q in range(1, 7)]
        self.assertEqual(diametros, sorted(diametros, reverse=True))
        self.assertGreater(len(set(diametros)), 3)
        with self.assertRaises(ValueError):
            cg._grade_destaques(0)
        with self.assertRaises(ValueError):
            cg._grade_destaques(7)

    def test_fundos_e_titulo_mes_ano(self) -> None:
        self.assertEqual(
            cg.FUNDOS_DESTAQUE,
            ("Bordô & Ouro", "Azul Mariano & Ouro", "Dourado & Marfim"),
        )
        self.assertEqual(
            cg.FRASE_DESTAQUE_MES,
            "Parabéns pelo exemplo, alegria e fidelidade no serviço ao altar!",
        )
        self.assertEqual(cg._titulo_mes_ano(12, 2026), "DEZEMBRO/2026")
        self.assertEqual(cg._titulo_mes_ano("dezembro", 2026), "DEZEMBRO/2026")
        self.assertEqual(cg._titulo_mes_ano("Março", 2026), "MARÇO/2026")
        self.assertEqual(cg._titulo_mes_ano("3", "2026"), "MARÇO/2026")
        with self.assertRaises(ValueError):
            cg._titulo_mes_ano(13, 2026)
        with self.assertRaises(ValueError):
            cg._titulo_mes_ano("mês inválido", 2026)
        self.assertEqual(cg.resolver_fundo_destaque(None), "Bordô & Ouro")
        self.assertEqual(cg.resolver_fundo_destaque(2), "Azul Mariano & Ouro")
        self.assertEqual(
            cg.resolver_fundo_destaque("dourado e marfim"), "Dourado & Marfim"
        )

    def test_gera_posters_1080_com_todas_as_quantidades(self) -> None:
        foto = _foto_bytes()
        for quantidade in range(1, 7):
            destaques = [
                {
                    "nome": f"Coroinha {indice} Sobrenome",
                    "categoria": "Assiduidade" if indice % 2 else "Anjo da Guarda",
                    "foto": foto if indice % 2 else None,
                }
                for indice in range(1, quantidade + 1)
            ]
            imagem, png = cg.gerar_card_destaques_mes(
                destaques, 12, 2026, fundo="Bordô & Ouro"
            )
            self.assertEqual(imagem.size, (1080, 1080))
            self.assertEqual(imagem.mode, "RGB")
            self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
            self.assertGreater(len(png), 80_000)
            desvio = ImageStat.Stat(imagem.convert("L")).stddev[0]
            self.assertGreater(desvio, 12)

    def test_tres_fundos_distintos_e_aceita_diferentes_fotos(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            caminho = Path(tmp) / "foto.png"
            Image.new("RGB", (260, 340), (30, 140, 90)).save(caminho)
            destaques = [
                {"nome": "Ana Clara", "categoria": "Assiduidade", "foto": _foto_bytes()},
                {"nome": "Bia", "categoria": "Formação & Quiz", "foto": caminho},
                {"nome": "Caio", "categoria": "Zelo Litúrgico", "foto": Image.new("RGB", (300, 300), (150, 60, 80))},
                {"nome": "Duda", "categoria": "Anjo da Guarda", "foto": None},
                {"nome": "Eva", "categoria": "Exemplo de Fé", "foto": _foto_bytes((90, 60, 140))},
            ]
            hashes: set[str] = set()
            for fundo in cg.FUNDOS_DESTAQUE:
                imagem, png = cg.gerar_card_destaques_mes(
                    destaques, "Dezembro", 2026, fundo=fundo
                )
                self.assertEqual(imagem.size, (1080, 1080))
                self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
                hashes.add(hashlib.sha256(imagem.tobytes()).hexdigest())
            self.assertEqual(len(hashes), 3)

    def test_valida_quantidade_e_nomes(self) -> None:
        with self.assertRaises(ValueError):
            cg.gerar_card_destaques_mes([], 12, 2026)
        with self.assertRaises(ValueError):
            cg.gerar_card_destaques_mes(["Ana"] * 7, 12, 2026)
        with self.assertRaises(ValueError):
            cg.gerar_card_destaques_mes([{"categoria": "Assiduidade"}], 12, 2026)
        with self.assertRaises(ValueError):
            cg.gerar_card_destaques_mes({"nome": "Ana"}, 12, 2026)
        # Também aceita uma lista simples de nomes.
        imagem, _ = cg.gerar_card_destaques_mes(["Ana Clara", "Bia"], 1, 2026)
        self.assertEqual(imagem.size, (1080, 1080))

    def test_foto_circular_com_enquadramento_no_rosto(self) -> None:
        foto = Image.new("RGB", (500, 700), (40, 90, 160))
        recorte = cg._foto_circular_destaque(foto, 240)
        self.assertEqual(recorte.size, (240, 240))
        self.assertEqual(recorte.getpixel((0, 0))[3], 0)
        self.assertEqual(recorte.getpixel((120, 120))[3], 255)
        self.assertEqual(cg.ENQUADRAMENTO_ROSTO, (0.5, 0.35))

    def test_mensagem_pronta_para_grupo_dos_pais(self) -> None:
        mensagem = cg.montar_mensagem_destaques_mes(
            [
                {"nome": "Alana Camile Soares", "categoria": "Assiduidade"},
                {"nome": "José da Silva", "categoria": "Anjo da Guarda"},
            ],
            "dezembro",
            2026,
        )
        self.assertIn("EQUIPE DESTAQUE DO MÊS — DEZEMBRO/2026", mensagem)
        self.assertIn("Alana Camile Soares — Assiduidade", mensagem)
        self.assertIn("José da Silva — Anjo da Guarda", mensagem)
        self.assertIn(cg.FRASE_DESTAQUE_MES, mensagem)
        self.assertIn("toda a nossa equipe", mensagem)


class TestDestaquesMesApp(unittest.TestCase):
    def test_pontuacao_combina_metricas_e_sugere_top5(self) -> None:
        item = {
            "serviu": 4,
            "substituicoes": 2,
            "reunioes_presentes": 3,
            "pontos_quiz": 5,
        }
        self.assertEqual(app._pontuacao_destaque_mes(item), 4 * 3 + 2 * 4 + 3 * 2 + 5)

        ranking = [
            {"coroinha_id": 1, "nome": "Ana", "ativo": 1, "serviu": 10, "substituicoes": 0, "reunioes_presentes": 0, "pontos_quiz": 0, "faltas": 0},
            {"coroinha_id": 2, "nome": "Bia", "ativo": 1, "serviu": 2, "substituicoes": 5, "reunioes_presentes": 0, "pontos_quiz": 0, "faltas": 0},
            {"coroinha_id": 3, "nome": "Caio", "ativo": 1, "serviu": 1, "substituicoes": 0, "reunioes_presentes": 6, "pontos_quiz": 0, "faltas": 0},
            {"coroinha_id": 4, "nome": "Duda", "ativo": 1, "serviu": 1, "substituicoes": 0, "reunioes_presentes": 0, "pontos_quiz": 15, "faltas": 0},
            {"coroinha_id": 5, "nome": "Eva", "ativo": 1, "serviu": 3, "substituicoes": 0, "reunioes_presentes": 0, "pontos_quiz": 0, "faltas": 0},
            {"coroinha_id": 6, "nome": "Inativo", "ativo": 0, "serviu": 99, "substituicoes": 9, "reunioes_presentes": 9, "pontos_quiz": 99, "faltas": 0},
            {"coroinha_id": 7, "nome": "Zero", "ativo": 1, "serviu": 0, "substituicoes": 0, "reunioes_presentes": 0, "pontos_quiz": 0, "faltas": 0},
        ]
        ids = app._sugerir_top_destaques(ranking, 5)
        self.assertEqual(len(ids), 5)
        self.assertNotIn(6, ids)
        self.assertNotIn(7, ids)
        # Bia (2*3+5*4=26), Duda (1*3+15=18), Ana (30) -> Ana na frente.
        self.assertEqual(ids[0], 1)
        self.assertEqual(set(ids), {1, 2, 3, 4, 5})
        self.assertEqual(app._sugerir_top_destaques(ranking, 2), [1, 2])
        self.assertEqual(app._sugerir_top_destaques(ranking[:1], 5), [1])

    def test_categoria_sugerida_por_ponto_forte(self) -> None:
        self.assertEqual(
            app._categoria_sugerida_destaque(
                {"serviu": 5, "substituicoes": 0, "reunioes_presentes": 0, "pontos_quiz": 0}
            ),
            "Assiduidade",
        )
        self.assertEqual(
            app._categoria_sugerida_destaque(
                {"serviu": 1, "substituicoes": 3, "reunioes_presentes": 0, "pontos_quiz": 0}
            ),
            "Anjo da Guarda",
        )
        self.assertEqual(
            app._categoria_sugerida_destaque(
                {"serviu": 1, "substituicoes": 0, "reunioes_presentes": 0, "pontos_quiz": 10}
            ),
            "Formação & Quiz",
        )
        self.assertEqual(
            app._categoria_sugerida_destaque(
                {"serviu": 1, "substituicoes": 0, "reunioes_presentes": 8, "pontos_quiz": 0}
            ),
            "Zelo Litúrgico",
        )
        self.assertEqual(
            app._categoria_sugerida_destaque({}),
            "Assiduidade",
        )
        self.assertIn("Assiduidade", app.CATEGORIAS_DESTAQUE_MES)
        self.assertIn("Anjo da Guarda", app.CATEGORIAS_DESTAQUE_MES)
        self.assertIn("Formação & Quiz", app.CATEGORIAS_DESTAQUE_MES)
        self.assertIn("Zelo Litúrgico", app.CATEGORIAS_DESTAQUE_MES)


def _ranking_teste() -> list[dict]:
    return [
        {
            "coroinha_id": 1,
            "nome": "Ana Clara Silva",
            "foto_path": None,
            "ativo": 1,
            "presentes": 9,
            "substituicoes": 1,
            "faltas": 1,
            "serviu": 10,
            "total_registros": 11,
            "taxa_presenca": 90.9,
            "pontos_quiz": 12,
            "reunioes_presentes": 3,
            "medalhas": [{"id": "dez_missas", "nome": "10 Missas Servidas"}],
            "proxima_medalha": {
                "id": "vinte_cinco_missas",
                "icone": "🏆",
                "nome": "25 Missas Servidas",
                "atual": 10,
                "alvo": 25,
                "restante": 15,
                "percentual": 40,
            },
        },
        {
            "coroinha_id": 2,
            "nome": "Bia Souza",
            "foto_path": None,
            "ativo": 1,
            "presentes": 5,
            "substituicoes": 0,
            "faltas": 0,
            "serviu": 5,
            "total_registros": 5,
            "taxa_presenca": 100.0,
            "pontos_quiz": 0,
            "reunioes_presentes": 0,
            "medalhas": [],
            "proxima_medalha": {
                "id": "dez_missas",
                "icone": "🏅",
                "nome": "10 Missas Servidas",
                "atual": 5,
                "alvo": 10,
                "restante": 5,
                "percentual": 50,
            },
        },
        {
            "coroinha_id": 3,
            "nome": "Caio Lima",
            "foto_path": None,
            "ativo": 1,
            "presentes": 2,
            "substituicoes": 1,
            "faltas": 0,
            "serviu": 3,
            "total_registros": 3,
            "taxa_presenca": 100.0,
            "pontos_quiz": 0,
            "reunioes_presentes": 0,
            "medalhas": [],
            "proxima_medalha": None,
        },
        {
            "coroinha_id": 4,
            "nome": "Duda Reis",
            "foto_path": None,
            "ativo": 1,
            "presentes": 1,
            "substituicoes": 0,
            "faltas": 0,
            "serviu": 1,
            "total_registros": 1,
            "taxa_presenca": 100.0,
            "pontos_quiz": 0,
            "reunioes_presentes": 0,
            "medalhas": [],
            "proxima_medalha": {
                "id": "cem_por_cento",
                "icone": "⭐",
                "nome": "100% Assíduo",
                "atual": 1,
                "alvo": 3,
                "restante": 2,
                "percentual": 33,
            },
        },
    ]


class TestPosterPodio(unittest.TestCase):
    def test_gera_poster_1080x1350_nos_tres_fundos(self) -> None:
        ranking = _ranking_teste()
        ranking[0]["foto"] = _foto_bytes()
        for fundo in cg.FUNDOS_DESTAQUE:
            imagem, png = cg.gerar_poster_podio(
                ranking,
                titulo="Ranking & Performance",
                subtitulo="Todo o período",
                capela="Capela São Sebastião",
                fundo=fundo,
            )
            self.assertEqual(imagem.size, (1080, 1350))
            self.assertEqual(imagem.mode, "RGB")
            self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
            self.assertGreater(len(png), 10_000)

    def test_validacoes_do_poster_podio(self) -> None:
        with self.assertRaises(ValueError):
            cg.gerar_poster_podio([])
        sem_missas = [dict(_ranking_teste()[0], serviu=0)]
        with self.assertRaises(ValueError):
            cg.gerar_poster_podio(sem_missas)
        # Pódio incompleto (só 1 pessoa) também funciona
        imagem, _ = cg.gerar_poster_podio(_ranking_teste()[:1])
        self.assertEqual(imagem.size, (1080, 1350))

    def test_medalha_principal_texto(self) -> None:
        item = {"medalhas": [{"nome": "10 Missas Servidas"}], "proxima_medalha": None}
        self.assertEqual(cg._medalha_principal_texto(item), "10 Missas Servidas")
        self.assertEqual(
            cg._medalha_principal_texto(
                {"medalhas": [], "proxima_medalha": {"nome": "25 Missas"}}
            ),
            "Próxima: 25 Missas",
        )
        self.assertEqual(cg._medalha_principal_texto({}), "Sem medalha ainda")


class TestRankingUiMelhorias(unittest.TestCase):
    def test_progresso_medalha_na_tabela(self) -> None:
        ranking = _ranking_teste()
        html_linha = app._linha_tabela_ranking(1, ranking[0])
        self.assertIn("Faltam 15 missas para", html_linha)
        self.assertIn("25 Missas Servidas", html_linha)
        self.assertIn("pc-progresso-barra", html_linha)
        self.assertIn("width:40%", html_linha)
        self.assertIn("pc-progresso-medalha", html_linha)
        # Coluna de reuniões/ensaios exibida na tabela (também usada na ordenação)
        self.assertIn('<td class="pc-num">3</td>', html_linha)
        # Sem próxima medalha não mostra progresso
        self.assertEqual(app._html_progresso_medalha(ranking[2]), "")
        # Unidades por tipo de medalha
        self.assertEqual(app._unidade_progresso_medalha("anjo_da_guarda"), ("substituição", "substituições"))
        self.assertEqual(app._unidade_progresso_medalha("coroinha_aplicado")[1], "reuniões/ensaios")
        self.assertEqual(app._unidade_progresso_medalha("cem_por_cento")[1], "participações")
        self.assertIn(
            "Faltam 2 participações para ⭐ 100% Assíduo",
            app._html_progresso_medalha(ranking[3]),
        )

    def test_podio_mostra_taxa_e_medalha_principal(self) -> None:
        html_podio = app._html_podio(_ranking_teste()[:3])
        self.assertIn("90,9% de assiduidade", html_podio)
        self.assertIn("10 Missas Servidas", html_podio)
        self.assertIn("100,0% de assiduidade", html_podio)
        self.assertIn("Sem medalha ainda", html_podio)
        self.assertIn("pc-ouro", html_podio)
        self.assertIn("pc-prata", html_podio)
        self.assertIn("pc-bronze", html_podio)

    def test_grafico_top10_todos_cores_e_media(self) -> None:
        ranking = [
            dict(_ranking_teste()[0], coroinha_id=i, nome=f"Pessoa {i}", serviu=i)
            for i in range(1, 13)
        ]
        fig = app._grafico_ranking(ranking, mostrar_todos=False)
        barras = fig.data[0]
        self.assertEqual(len(barras.x), 10)
        self.assertEqual(barras.x[0], 10)
        # Média das 12 pessoas = 6.5 aparece nas formas/annotations
        self.assertTrue(fig.layout.shapes)
        self.assertEqual(fig.layout.shapes[0].x0, 6.5)
        self.assertIn("Média: 6,5", fig.layout.annotations[0].text)
        cores = list(barras.marker.color)
        # A última barra (top 1) é ouro, a penúltima (top 2) é prata, a antepenúltima bronze
        self.assertEqual(cores[-1], "#e3b23c")
        self.assertEqual(cores[-2], "#9aa4b2")
        self.assertEqual(cores[-3], "#c98a4b")
        fig_todos = app._grafico_ranking(ranking, mostrar_todos=True)
        self.assertEqual(len(fig_todos.data[0].x), 12)

    def test_cards_lideres_e_quase_la(self) -> None:
        import ranking_utils as ru

        ranking = _ranking_teste()
        lideres = ru.lideres_por_categoria(ranking)
        html_lideres = app._html_lideres_categoria(lideres)
        self.assertIn("pc-lider-card", html_lideres)
        self.assertIn("Mais missas servidas", html_lideres)
        self.assertIn("Ana Clara Silva", html_lideres)
        quase = ru.quase_la(ranking)
        html_quase = app._html_quase_la(quase)
        self.assertIn("pc-quase-card", html_quase)
        self.assertIn("Faltam 15 missas para", html_quase)
        self.assertIn("pc-progresso-barra", html_quase)

    def test_grafico_evolucao_mensal(self) -> None:
        serie = [
            {"rotulo": "nov/26", "serviu": 2, "faltas": 1},
            {"rotulo": "dez/26", "serviu": 4, "faltas": 0},
            {"rotulo": "jan/27", "serviu": 3, "faltas": 0},
        ]
        fig = app._grafico_evolucao_mensal(serie)
        self.assertEqual(len(fig.data), 2)
        self.assertEqual(list(fig.data[0].x), ["nov/26", "dez/26", "jan/27"])
        self.assertEqual(list(fig.data[0].y), [2, 4, 3])
        self.assertEqual(list(fig.data[1].y), [1, 0, 0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
