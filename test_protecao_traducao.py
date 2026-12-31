# -*- coding: utf-8 -*-
"""Testes da proteção contra tradução automática do navegador."""

from __future__ import annotations

import inspect
import unittest

import app


class TestProtecaoTraducao(unittest.TestCase):
    def test_helper_injeta_meta_e_script_notranslate(self) -> None:
        fonte = inspect.getsource(app._proteger_contra_traducao)
        self.assertIn('name="google" content="notranslate"', fonte)
        self.assertIn("st.iframe(", fonte)
        script = app._TRADUCAO_SCRIPT
        self.assertIn('setAttribute("translate", "no")', script)
        self.assertIn('setAttribute("content", "notranslate")', script)
        self.assertIn('setAttribute("name", nome)', script)
        self.assertIn('"google"', script)
        self.assertIn("window.parent.document", script)

    def test_chamado_no_inicio_do_main_apos_set_page_config(self) -> None:
        fonte = inspect.getsource(app.main)
        pos_config = fonte.index("st.set_page_config(")
        pos_protecao = fonte.index("_proteger_contra_traducao()")
        pos_estilos = fonte.index("_aplicar_estilos()")
        self.assertLess(pos_config, pos_protecao)
        self.assertLess(pos_protecao, pos_estilos)


if __name__ == "__main__":
    unittest.main()
