# -*- coding: utf-8 -*-
"""Testes das regras de Função / Cargo (Coroinhas x Coordenadores)."""

from __future__ import annotations

import unittest

import app
import database as db


class TestCargosApp(unittest.TestCase):
    def test_filtro_rapido_coordenadores_e_cerimoniarios(self) -> None:
        coroinhas = [
            {"id": 1, "nome": "Ana", "cargo": "Coroinha"},
            {"id": 2, "nome": "Maria", "cargo": "Coordenador(a)"},
            {"id": 3, "nome": "João", "cargo": "Coordenador(a) Geral"},
            {"id": 4, "nome": "Clara", "cargo": "Cerimoniário(a)"},
        ]
        self.assertIn("👔 Coordenadores", app.FILTROS_TEMPO_PASTORAL)
        self.assertIn("🕯️ Cerimoniários", app.FILTROS_TEMPO_PASTORAL)
        filtrados = app._filtrar_por_tempo_pastoral(
            coroinhas, "👔 Coordenadores"
        )
        self.assertEqual([c["nome"] for c in filtrados], ["Maria", "João"])
        cerimoniarios = app._filtrar_por_tempo_pastoral(
            coroinhas, "🕯️ Cerimoniários"
        )
        self.assertEqual([c["nome"] for c in cerimoniarios], ["Clara"])
        # Filtro "Todos" continua devolvendo todos os cadastros.
        self.assertEqual(
            len(app._filtrar_por_tempo_pastoral(coroinhas, "Todos")), 4
        )

    def test_selos_de_cargo(self) -> None:
        self.assertEqual(
            app._html_selo_cargo({"cargo": "Coroinha"}), ""
        )
        self.assertIn(
            "👔 Coordenador(a)",
            app._html_selo_cargo({"cargo": "Coordenador(a)"}),
        )
        self.assertIn(
            "👑 Coordenador(a) Geral",
            app._html_selo_cargo({"cargo": "Coordenador(a) Geral"}),
        )
        selo_cerimoniario = app._html_selo_cargo(
            {"cargo": "Cerimoniário(a)"}
        )
        self.assertIn("🕯️ Cerimoniário(a)", selo_cerimoniario)
        self.assertIn("pc-tag-cerimoniario", selo_cerimoniario)
        # Cadastros antigos sem a coluna cargo continuam como Coroinha.
        self.assertEqual(app._html_selo_cargo({}), "")
        self.assertEqual(db._cargo_seguro(None), "Coroinha")
        self.assertEqual(db._cargo_seguro("Coordenador Geral"), "Coordenador(a) Geral")
        self.assertEqual(db._normalizar_cargo("coordenadora"), "Coordenador(a)")
        self.assertEqual(
            db._normalizar_cargo("cerimoniaria"), "Cerimoniário(a)"
        )
        self.assertEqual(
            db._normalizar_cargo("Cerimoniário(a)"), "Cerimoniário(a)"
        )

    def test_lista_de_cargos(self) -> None:
        self.assertEqual(
            db.CARGOS,
            (
                "Coroinha",
                "Cerimoniário(a)",
                "Coordenador(a)",
                "Coordenador(a) Geral",
            ),
        )
        self.assertEqual(db.CARGO_PADRAO, "Coroinha")


if __name__ == "__main__":
    unittest.main(verbosity=2)
