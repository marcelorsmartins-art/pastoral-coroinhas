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


class TestProgressoMedalhas(unittest.TestCase):
    def test_progresso_ordena_por_percentual(self) -> None:
        itens = conquistas.progresso_medalhas(9, 0, 0, 9, 0)
        self.assertEqual(itens[0]["id"], "dez_missas")
        self.assertEqual(itens[0]["atual"], 9)
        self.assertEqual(itens[0]["alvo"], 10)
        self.assertEqual(itens[0]["restante"], 1)
        self.assertEqual(itens[0]["percentual"], 90)
        self.assertEqual(
            [item["id"] for item in itens],
            ["dez_missas", "vinte_cinco_missas", "anjo_da_guarda", "coroinha_aplicado"],
        )

    def test_cem_por_cento_so_aparece_sem_faltas(self) -> None:
        sem_falta = conquistas.progresso_medalhas(1, 0, 0, 1, 0)
        cem = [item for item in sem_falta if item["id"] == "cem_por_cento"][0]
        self.assertEqual((cem["atual"], cem["alvo"], cem["restante"], cem["percentual"]), (1, 3, 2, 33))
        com_falta = conquistas.progresso_medalhas(1, 0, 1, 2, 0)
        self.assertNotIn("cem_por_cento", [item["id"] for item in com_falta])

    def test_proxima_medalha(self) -> None:
        self.assertEqual(conquistas.proxima_medalha(10, 0, 0, 10)["id"], "vinte_cinco_missas")
        self.assertEqual(conquistas.proxima_medalha(2, 0, 0, 2)["id"], "cem_por_cento")
        self.assertIsNone(conquistas.proxima_medalha(25, 3, 0, 28, 3))
        self.assertEqual(
            conquistas.proxima_medalha(0, 2, 0, 2, 0)["id"], "anjo_da_guarda"
        )
        self.assertEqual(
            conquistas.proxima_medalha("x", None, None, None, None)["id"], "dez_missas"
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
