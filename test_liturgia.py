# -*- coding: utf-8 -*-
"""Testes do cálculo do Tempo Litúrgico (executar: python -m unittest -v test_liturgia)."""

from __future__ import annotations

import unittest
from datetime import date, datetime

import liturgia


class TestPascoaEDatasMoveis(unittest.TestCase):
    def test_pascoa_anos_conhecidos(self) -> None:
        esperados = {
            2000: date(2000, 4, 23),
            2024: date(2024, 3, 31),
            2025: date(2025, 4, 20),
            2026: date(2026, 4, 5),
            2027: date(2027, 3, 28),
            2028: date(2028, 4, 16),
            2038: date(2038, 4, 25),
        }
        for ano, data_esperada in esperados.items():
            with self.subTest(ano=ano):
                self.assertEqual(liturgia.calcular_pascoa(ano), data_esperada)

    def test_datas_moveis_de_2026(self) -> None:
        self.assertEqual(liturgia.quarta_feira_cinzas(2026), date(2026, 2, 18))
        self.assertEqual(liturgia.domingo_ramos(2026), date(2026, 3, 29))
        self.assertEqual(liturgia.quinta_feira_santa(2026), date(2026, 4, 2))
        self.assertEqual(liturgia.sexta_feira_santa(2026), date(2026, 4, 3))
        self.assertEqual(liturgia.sabado_santo(2026), date(2026, 4, 4))
        self.assertEqual(liturgia.pentecostes(2026), date(2026, 5, 24))

    def test_advento_e_batismo(self) -> None:
        self.assertEqual(liturgia.inicio_advento(2025), date(2025, 11, 30))
        self.assertEqual(liturgia.inicio_advento(2026), date(2026, 11, 29))
        # Quando 25/12 cai num domingo, o 4º domingo do Advento é 18/12.
        self.assertEqual(liturgia.inicio_advento(2022), date(2022, 11, 27))
        self.assertEqual(liturgia.batismo_do_senhor(2026), date(2026, 1, 11))
        self.assertEqual(liturgia.batismo_do_senhor(2027), date(2027, 1, 10))

    def test_validacoes(self) -> None:
        with self.assertRaises(ValueError):
            liturgia.calcular_pascoa(1500)
        with self.assertRaises(ValueError):
            liturgia.tempo_liturgico("data que não existe")
        with self.assertRaises(ValueError):
            liturgia.tempo_liturgico(None)


class TestTempoLiturgico(unittest.TestCase):
    def _assert_tempo(
        self, data: date, nome: str, cor: str, tempo_base: str | None = None
    ) -> liturgia.TempoLiturgico:
        tempo = liturgia.tempo_liturgico(data)
        self.assertEqual(tempo.data, data)
        self.assertEqual(tempo.nome, nome)
        self.assertEqual(tempo.cor, cor)
        self.assertEqual(tempo.fundo_arquivo, liturgia.FUNDO_POR_COR[cor])
        if tempo_base is not None:
            self.assertEqual(tempo.tempo_base, tempo_base)
        return tempo

    def test_tempo_do_natal_e_tempo_comum_em_janeiro(self) -> None:
        self._assert_tempo(
            date(2025, 12, 25), "Tempo do Natal", liturgia.COR_BRANCO_DOURADO
        )
        self._assert_tempo(date(2026, 1, 1), "Tempo do Natal", liturgia.COR_BRANCO_DOURADO)
        self._assert_tempo(
            date(2026, 1, 11), "Tempo do Natal", liturgia.COR_BRANCO_DOURADO
        )
        self._assert_tempo(date(2026, 1, 12), "Tempo Comum", liturgia.COR_VERDE)
        self._assert_tempo(date(2027, 1, 10), "Tempo do Natal", liturgia.COR_BRANCO_DOURADO)
        self._assert_tempo(date(2027, 1, 11), "Tempo Comum", liturgia.COR_VERDE)

    def test_festa_de_sao_sebastiao_e_vermelho(self) -> None:
        self._assert_tempo(
            date(2026, 1, 20),
            "Festa de São Sebastião",
            liturgia.COR_VERMELHO,
            "Tempo Comum",
        )
        self._assert_tempo(
            date(2027, 1, 20),
            "Festa de São Sebastião",
            liturgia.COR_VERMELHO,
            "Tempo Comum",
        )
        self._assert_tempo(date(2026, 1, 19), "Tempo Comum", liturgia.COR_VERDE)
        self._assert_tempo(date(2026, 1, 21), "Tempo Comum", liturgia.COR_VERDE)

    def test_quaresma_roxo_com_especiais_em_vermelho(self) -> None:
        self._assert_tempo(date(2026, 2, 17), "Tempo Comum", liturgia.COR_VERDE)
        self._assert_tempo(
            date(2026, 2, 18), "Quaresma", liturgia.COR_ROXO, "Quaresma"
        )
        self._assert_tempo(date(2026, 3, 28), "Quaresma", liturgia.COR_ROXO)
        self._assert_tempo(
            date(2026, 3, 29),
            "Domingo de Ramos",
            liturgia.COR_VERMELHO,
            "Quaresma",
        )
        self._assert_tempo(date(2026, 4, 2), "Quaresma", liturgia.COR_ROXO)
        self._assert_tempo(
            date(2026, 4, 3),
            "Sexta-feira Santa",
            liturgia.COR_VERMELHO,
            "Quaresma",
        )
        self._assert_tempo(date(2026, 4, 4), "Quaresma", liturgia.COR_ROXO)

    def test_tempo_pascal_branco_dourado_e_pentecostes_vermelho(self) -> None:
        self._assert_tempo(
            date(2026, 4, 5), "Tempo Pascal", liturgia.COR_BRANCO_DOURADO, "Tempo Pascal"
        )
        self._assert_tempo(date(2026, 5, 23), "Tempo Pascal", liturgia.COR_BRANCO_DOURADO)
        self._assert_tempo(
            date(2026, 5, 24),
            "Pentecostes",
            liturgia.COR_VERMELHO,
            "Tempo Pascal",
        )
        self._assert_tempo(date(2026, 5, 25), "Tempo Comum", liturgia.COR_VERDE)

    def test_advento_roxo_e_natal_branco_dourado(self) -> None:
        self._assert_tempo(date(2026, 11, 28), "Tempo Comum", liturgia.COR_VERDE)
        self._assert_tempo(date(2026, 11, 29), "Advento", liturgia.COR_ROXO, "Advento")
        self._assert_tempo(date(2026, 12, 24), "Advento", liturgia.COR_ROXO)
        self._assert_tempo(
            date(2026, 12, 25), "Tempo do Natal", liturgia.COR_BRANCO_DOURADO
        )
        self._assert_tempo(
            date(2026, 12, 31), "Tempo do Natal", liturgia.COR_BRANCO_DOURADO
        )

    def test_aceita_string_e_datetime(self) -> None:
        self.assertEqual(
            liturgia.tempo_liturgico("2026-04-05").nome, "Tempo Pascal"
        )
        self.assertEqual(
            liturgia.tempo_liturgico("05/04/2026").nome, "Tempo Pascal"
        )
        self.assertEqual(
            liturgia.tempo_liturgico(datetime(2026, 12, 25, 19, 30)).nome,
            "Tempo do Natal",
        )
        self.assertEqual(liturgia.cor_liturgica("2026-03-29"), liturgia.COR_VERMELHO)
        self.assertEqual(
            liturgia.fundo_liturgico(date(2026, 3, 29)),
            "vermelho_festa_martir.png",
        )

    def test_quatro_cores_e_fundos_distintos(self) -> None:
        self.assertEqual(set(liturgia.CORES_LITURGICAS), set(liturgia.FUNDO_POR_COR))
        self.assertEqual(len(set(liturgia.FUNDO_POR_COR.values())), 4)
        self.assertEqual(
            liturgia.FUNDO_POR_COR,
            {
                "Verde": "verde_tempo_comum.png",
                "Roxo": "roxo_quaresma_advento.png",
                "Branco/Dourado": "branco_festivo.png",
                "Vermelho": "vermelho_festa_martir.png",
            },
        )

    def test_atributos_de_exibicao(self) -> None:
        tempo = liturgia.tempo_liturgico(date(2026, 2, 18))
        self.assertEqual(tempo.classe_css, "roxo")
        self.assertEqual(tempo.emoji, "🟣")
        self.assertEqual(tempo.rotulo, "Quaresma — Roxo")
        self.assertEqual(liturgia.tempo_liturgico(date(2026, 4, 5)).classe_css, "branco")


if __name__ == "__main__":
    unittest.main(verbosity=2)
