# -*- coding: utf-8 -*-
"""Testes das regras de Tempo de Serviço (Data de Ingresso / Investidura)."""

from __future__ import annotations

import unittest
from datetime import date
from unittest import mock

import app


class TestTempoPastoral(unittest.TestCase):
    def test_calcular_tempo_pastoral_anos_e_meses(self) -> None:
        with mock.patch.object(app, "_meses_desde", return_value=(5, 2)):
            self.assertEqual(
                app.calcular_tempo_pastoral("2021-05-10"), "5 anos e 2 meses"
            )
        with mock.patch.object(app, "_meses_desde", return_value=(0, 3)):
            self.assertEqual(app.calcular_tempo_pastoral("2026-09-10"), "3 meses")
        with mock.patch.object(app, "_meses_desde", return_value=(0, 0)):
            self.assertEqual(
                app.calcular_tempo_pastoral("2026-12-30"), "menos de 1 mês"
            )
        with mock.patch.object(app, "_meses_desde", return_value=(5, 0)):
            self.assertEqual(app.calcular_tempo_pastoral("2021-12-30"), "5 anos")
        with mock.patch.object(app, "_meses_desde", return_value=(0, 1)):
            self.assertEqual(app.calcular_tempo_pastoral("2026-11-30"), "1 mês")
        with mock.patch.object(app, "_meses_desde", return_value=None):
            self.assertIsNone(app.calcular_tempo_pastoral("2030-01-01"))
        self.assertIsNone(app.calcular_tempo_pastoral(None))
        self.assertIsNone(app.calcular_tempo_pastoral(""))
        self.assertIsNone(app.calcular_tempo_pastoral("data inválida"))

    def test_calcular_tempo_pastoral_com_data_real(self) -> None:
        hoje = date.today()
        try:
            inicio = hoje.replace(year=hoje.year - 5)
        except ValueError:  # 29 de fevereiro
            inicio = hoje.replace(year=hoje.year - 5, day=28)
        self.assertEqual(app.calcular_tempo_pastoral(inicio), "5 anos")
        mes_inicio = hoje.month - 3
        ano_inicio = hoje.year
        if mes_inicio <= 0:
            mes_inicio += 12
            ano_inicio -= 1
        inicio_3_meses = date(ano_inicio, mes_inicio, 1).replace(day=1)
        self.assertEqual(
            app.calcular_tempo_pastoral(inicio_3_meses), "3 meses"
        )

    def test_selos_automaticos_por_tempo_de_casa(self) -> None:
        with mock.patch.object(app, "_meses_totais_pastoral", return_value=5):
            self.assertEqual(
                app._selo_tempo_pastoral("2026-07-30"),
                ("🆕 Novato", "pc-tag-novato"),
            )
        with mock.patch.object(app, "_meses_totais_pastoral", return_value=6):
            self.assertIsNone(app._selo_tempo_pastoral("2026-06-30"))
        with mock.patch.object(app, "_meses_totais_pastoral", return_value=35):
            self.assertIsNone(app._selo_tempo_pastoral("2023-01-30"))
        with mock.patch.object(app, "_meses_totais_pastoral", return_value=36):
            self.assertEqual(
                app._selo_tempo_pastoral("2023-12-30"),
                ("🎖️ Veterano (3+ anos)", "pc-tag-veterano"),
            )
        with mock.patch.object(app, "_meses_totais_pastoral", return_value=59):
            self.assertEqual(
                app._selo_tempo_pastoral("2021-01-30"),
                ("🎖️ Veterano (3+ anos)", "pc-tag-veterano"),
            )
        with mock.patch.object(app, "_meses_totais_pastoral", return_value=60):
            self.assertEqual(
                app._selo_tempo_pastoral("2021-12-30"),
                ("👑 Veterano Ouro (5+ anos)", "pc-tag-veterano-ouro"),
            )
        self.assertIsNone(app._selo_tempo_pastoral(None))

    def test_filtro_rapido_de_tempo_pastoral(self) -> None:
        coroinhas = [
            {"id": 1, "nome": "Novato", "data_ingresso": "3"},
            {"id": 2, "nome": "Meio", "data_ingresso": "24"},
            {"id": 3, "nome": "Veterano", "data_ingresso": "40"},
            {"id": 4, "nome": "Ouro", "data_ingresso": "80"},
            {"id": 5, "nome": "Sem data", "data_ingresso": None},
        ]
        mapa = {"3": 3, "24": 24, "40": 40, "80": 80, None: None}
        with mock.patch.object(
            app,
            "_meses_totais_pastoral",
            side_effect=lambda valor: mapa.get(valor),
        ):
            self.assertEqual(
                [c["nome"] for c in app._filtrar_por_tempo_pastoral(coroinhas, "Todos")],
                ["Novato", "Meio", "Veterano", "Ouro", "Sem data"],
            )
            self.assertEqual(
                [
                    c["nome"]
                    for c in app._filtrar_por_tempo_pastoral(
                        coroinhas, "🆕 Novatos (< 6 meses)"
                    )
                ],
                ["Novato"],
            )
            self.assertEqual(
                [
                    c["nome"]
                    for c in app._filtrar_por_tempo_pastoral(
                        coroinhas, "🎖️ Veteranos (3+ anos)"
                    )
                ],
                ["Veterano", "Ouro"],
            )

    def test_tags_do_coroinha_incluem_selo_de_tempo(self) -> None:
        coroinha = {
            "nivel_experiencia": "Experiente",
            "data_ingresso": "2026-10-30",
            "restricoes_dias": None,
            "indisponivel_ate": None,
        }
        with mock.patch.object(app, "_meses_desde", return_value=(0, 2)):
            html_tags = app._html_tags_coroinha(coroinha)
            self.assertIn("Experiente", html_tags)
            self.assertIn("🆕 Novato", html_tags)
            self.assertEqual(
                app._texto_tempo_pastoral("2026-10-30"),
                "⛪ 2 meses na pastoral",
            )
        with mock.patch.object(app, "_meses_desde", return_value=(5, 0)):
            self.assertIn(
                "👑 Veterano Ouro (5+ anos)",
                app._html_tags_coroinha(coroinha),
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
