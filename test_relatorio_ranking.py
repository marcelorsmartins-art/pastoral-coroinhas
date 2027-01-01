# -*- coding: utf-8 -*-
"""Testes da exportação do ranking (CSV, PDF e mensagem para WhatsApp)."""

from __future__ import annotations

import unittest

import relatorio_ranking as rr


def _ranking() -> list[dict]:
    return [
        {
            "coroinha_id": 1,
            "nome": "Ana Clara",
            "serviu": 12,
            "presentes": 10,
            "substituicoes": 2,
            "faltas": 1,
            "taxa_presenca": 92.3,
            "pontos_quiz": 15,
            "reunioes_presentes": 4,
            "medalhas": [{"nome": "10 Missas Servidas"}],
            "proxima_medalha": {
                "id": "vinte_cinco_missas",
                "nome": "25 Missas Servidas",
                "atual": 12,
                "alvo": 25,
                "restante": 13,
                "percentual": 48,
            },
        },
        {
            "coroinha_id": 2,
            "nome": "Bia Souza",
            "serviu": 1,
            "presentes": 1,
            "substituicoes": 0,
            "faltas": 0,
            "taxa_presenca": 100.0,
            "pontos_quiz": 0,
            "reunioes_presentes": 0,
            "medalhas": [],
            "proxima_medalha": None,
        },
    ]


class TestRelatorioRanking(unittest.TestCase):
    def test_csv_com_bom_cabecalho_e_linhas(self) -> None:
        conteudo = rr.gerar_csv_ranking(_ranking(), {1: "Coroinha", 2: "Cerimoniário(a)"})
        self.assertTrue(conteudo.startswith(b"\xef\xbb\xbf"))
        texto = conteudo.decode("utf-8-sig")
        linhas = texto.splitlines()
        self.assertEqual(linhas[0], ";".join(rr.CABECALHOS_CSV))
        self.assertEqual(len(linhas), 3)
        self.assertIn("1º;Ana Clara;Coroinha;12;10;2;1;92,3%;15;4", linhas[1])
        self.assertIn("10 Missas Servidas", linhas[1])
        self.assertIn("25 Missas Servidas (12/25)", linhas[1])
        self.assertIn("2º;Bia Souza;Cerimoniário(a);1;1;0;0;100,0%;0;0", linhas[2])
        with self.assertRaises(ValueError):
            rr.gerar_csv_ranking([])

    def test_csv_sem_mapa_de_cargos_usa_padrao(self) -> None:
        texto = rr.gerar_csv_ranking(_ranking()).decode("utf-8-sig")
        self.assertIn("1º;Ana Clara;Coroinha", texto)
        ranking = _ranking()
        ranking[0]["cargo"] = "Cerimoniário(a)"
        texto = rr.gerar_csv_ranking(ranking).decode("utf-8-sig")
        self.assertIn("1º;Ana Clara;Cerimoniário(a)", texto)

    def test_pdf_valido_e_titulo(self) -> None:
        pdf = rr.gerar_pdf_ranking(
            _ranking(),
            titulo="Ranking & Performance",
            subtitulo="Este mês",
            capela="Capela São Sebastião",
            mapa_cargos={1: "Coroinha"},
        )
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertGreater(len(pdf), 1000)
        with self.assertRaises(ValueError):
            rr.gerar_pdf_ranking([])

    def test_mensagem_pronta_para_whatsapp(self) -> None:
        mensagem = rr.montar_mensagem_ranking(
            _ranking(), titulo="Ranking & Performance", subtitulo="Este mês", limite=1
        )
        self.assertIn("RANKING & PERFORMANCE — ESTE MÊS", mensagem)
        self.assertIn("🥇 Ana Clara — 12 missas servidas • 92,3% de assiduidade", mensagem)
        self.assertNotIn("Bia Souza", mensagem)
        mensagem_todos = rr.montar_mensagem_ranking(_ranking(), limite=5)
        self.assertIn("🥈 Bia Souza — 1 missa servida • 100,0% de assiduidade", mensagem_todos)
        with self.assertRaises(ValueError):
            rr.montar_mensagem_ranking([])

    def test_formatar_taxa_e_medalhas(self) -> None:
        self.assertEqual(rr._formatar_taxa(None), "0,0%")
        self.assertEqual(rr._formatar_taxa("85.55"), "85,5%")
        item = {"medalhas": [{"nome": "X"}, "Y", {"id": "z"}, {}]}
        self.assertEqual(rr._texto_medalhas(item), "X, Y, z")

    def test_csv_e_pdf_preservam_posicao_original(self) -> None:
        ranking = _ranking()
        ranking[1]["posicao_ranking"] = 7
        texto = rr.gerar_csv_ranking(ranking).decode("utf-8-sig")
        self.assertIn("7º;Bia Souza", texto)
        self.assertIn("1º;Ana Clara", texto)
        pdf = rr.gerar_pdf_ranking(ranking)
        self.assertTrue(pdf.startswith(b"%PDF"))

    def test_pdf_escapa_marcacao_reportlab(self) -> None:
        ranking = _ranking()
        ranking[0]["nome"] = "Ana <b>Silva & Cia</b>"
        ranking[0]["cargo"] = "Cargo <teste>"
        pdf = rr.gerar_pdf_ranking(
            ranking,
            titulo="Ranking <A&B>",
            subtitulo="Período <2026>",
            capela="Capela & São <Pedro>",
        )
        self.assertTrue(pdf.startswith(b"%PDF"))

    def test_mensagem_ignora_quem_tem_zero_missas(self) -> None:
        ranking = _ranking()
        ranking[0]["serviu"] = 0
        mensagem = rr.montar_mensagem_ranking(ranking, limite=5)
        self.assertNotIn("Ana Clara", mensagem)
        self.assertIn("Bia Souza", mensagem)
        with self.assertRaises(ValueError):
            rr.montar_mensagem_ranking([dict(ranking[0], serviu=0)], limite=5)


if __name__ == "__main__":
    unittest.main(verbosity=2)
