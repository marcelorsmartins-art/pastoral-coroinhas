# -*- coding: utf-8 -*-
"""Testes das medalhas/conquistas (gamificação)."""

from __future__ import annotations

import unittest

import conquistas


def nomes(*args, **kwargs) -> list[str]:
    return [m["nome"] for m in conquistas.calcular_medalhas(*args, **kwargs)]


class TestCalcularMedalhas(unittest.TestCase):
    def test_sem_medalhas(self) -> None:
        self.assertEqual(nomes(0, 0, 0, 0), [])
        self.assertEqual(nomes(1, 1, 0, 2), [])
        self.assertEqual(nomes(9, 2, 1, 12), [])

    def test_10_missas_e_limite(self) -> None:
        self.assertEqual(nomes(9, 0, 1, 10), [])
        self.assertEqual(
            nomes(10, 0, 0, 10), ["10 Missas Servidas", "100% Assíduo"]
        )
        self.assertEqual(
            nomes(10, 0, 1, 11), ["10 Missas Servidas"]
        )

    def test_25_missas_e_cumulativa(self) -> None:
        self.assertEqual(
            nomes(24, 0, 0, 24), ["10 Missas Servidas", "100% Assíduo"]
        )
        self.assertEqual(
            nomes(25, 0, 0, 25),
            ["10 Missas Servidas", "25 Missas Servidas", "100% Assíduo"],
        )

    def test_anjo_da_guarda_por_substituicoes(self) -> None:
        self.assertEqual(nomes(0, 2, 0, 2), [])
        self.assertEqual(
            nomes(0, 3, 0, 3), ["Anjo da Guarda", "100% Assíduo"]
        )
        self.assertEqual(
            nomes(5, 3, 1, 9), ["Anjo da Guarda"]
        )

    def test_cem_por_cento_assiduo(self) -> None:
        self.assertEqual(nomes(2, 0, 0, 2), [])
        self.assertEqual(nomes(3, 0, 0, 3), ["100% Assíduo"])
        self.assertEqual(nomes(3, 0, 1, 4), [])

    def test_combinacao_de_todas_as_medalhas(self) -> None:
        self.assertEqual(
            nomes(30, 4, 1, 35),
            ["10 Missas Servidas", "25 Missas Servidas", "Anjo da Guarda"],
        )
        self.assertEqual(
            nomes(25, 3, 0, 28),
            [
                "10 Missas Servidas",
                "25 Missas Servidas",
                "Anjo da Guarda",
                "100% Assíduo",
            ],
        )

    def test_coroinha_aplicado_por_reunioes(self) -> None:
        self.assertEqual(nomes(0, 0, 0, 0, 2), [])
        self.assertEqual(
            nomes(0, 0, 0, 0, 3), ["Coroinha Aplicado"]
        )
        self.assertEqual(
            nomes(1, 1, 0, 2, 5), ["Coroinha Aplicado"]
        )
        self.assertEqual(
            nomes(25, 3, 0, 28, 3),
            [
                "10 Missas Servidas",
                "25 Missas Servidas",
                "Anjo da Guarda",
                "100% Assíduo",
                "Coroinha Aplicado",
            ],
        )
        self.assertEqual(nomes(0, 0, 0, 0, "x"), [])
        self.assertEqual(nomes(0, 0, 0, 0, "3"), ["Coroinha Aplicado"])

    def test_total_registros_informado_e_valores_invalidos(self) -> None:
        # total_registros explícito vale para a assiduidade
        self.assertEqual(nomes(2, 0, 0, 3), ["100% Assíduo"])
        self.assertEqual(nomes("10", "3", "0", "13"),
                         ["10 Missas Servidas", "Anjo da Guarda", "100% Assíduo"])
        self.assertEqual(nomes(-5, "x", None, None), [])

    def test_retorna_copias_e_metadados_completos(self) -> None:
        medalhas = conquistas.calcular_medalhas(25, 3, 0, 28)
        self.assertEqual(len(medalhas), 4)
        self.assertEqual(
            [m["icone"] for m in medalhas], ["🏅", "🏆", "🔥", "⭐"]
        )
        self.assertTrue(all(m["descricao"] for m in medalhas))
        ids = [m["id"] for m in conquistas.MEDALHAS]
        self.assertEqual(len(ids), len(set(ids)))
        medalhas[0]["nome"] = "Alterado"
        self.assertEqual(
            conquistas.MEDALHAS_POR_ID["dez_missas"]["nome"], "10 Missas Servidas"
        )

    def test_coroinha_aplicado_metadados(self) -> None:
        medalhas = conquistas.calcular_medalhas(25, 3, 0, 28, 3)
        self.assertEqual(len(medalhas), 5)
        self.assertEqual(
            [m["icone"] for m in medalhas], ["🏅", "🏆", "🔥", "⭐", "📚"]
        )
        self.assertEqual(medalhas[-1]["id"], "coroinha_aplicado")
        self.assertEqual(conquistas.MEDALHAS[-1]["nome"], "Coroinha Aplicado")

    def test_nomes_medalhas(self) -> None:
        self.assertEqual(conquistas.nomes_medalhas(None), [])
        self.assertEqual(
            conquistas.nomes_medalhas(
                [{"nome": "10 Missas Servidas"}, "Anjo da Guarda", {}, {"id": "x"}]
            ),
            ["10 Missas Servidas", "Anjo da Guarda", "x"],
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
