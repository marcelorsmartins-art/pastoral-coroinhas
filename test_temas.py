# -*- coding: utf-8 -*-
"""Testes do seletor de temas visuais (executar: python -m unittest -v test_temas)."""

from __future__ import annotations

import unittest

import app

PALETAS_ESPERADAS: dict[str, tuple[str, str, str, str, str, str]] = {
    "1. Bordô Litúrgico (Padrão)": (
        "#450a0a", "#7f1d1d", "#991b1b", "#f59e0b", "#faf8f5", "#fef3c7",
    ),
    "2. Azul Mariano": (
        "#0f172a", "#1e3a8a", "#1d4ed8", "#f59e0b", "#f1f5f9", "#dbeafe",
    ),
    "3. Verde Tempo Comum": (
        "#052e16", "#166534", "#15803d", "#eab308", "#f4f8f5", "#dcfce7",
    ),
    "4. Roxo Advento / Quaresma": (
        "#2e1065", "#581c87", "#6b21a8", "#f59e0b", "#f7f5fa", "#f3e8ff",
    ),
    "5. Dourado & Marfim (Solenidade)": (
        "#422006", "#92400e", "#b45309", "#fbbf24", "#fcfaf6", "#fef3c7",
    ),
    "6. Vermelho Mártires / Pentecostes": (
        "#450a0a", "#b91c1c", "#dc2626", "#fcd34d", "#fdf7f7", "#fee2e2",
    ),
    "7. Azul Petróleo Moderno": (
        "#042f2e", "#115e59", "#0f766e", "#f59e0b", "#f2f8f8", "#ccfbf1",
    ),
    "8. Grafite & Ouro (Minimalista)": (
        "#09090b", "#27272a", "#3f3f46", "#f59e0b", "#f4f4f5", "#e4e4e7",
    ),
    "9. Terracota Acolhedor": (
        "#431407", "#9a3412", "#c2410c", "#fbbf24", "#fbf7f5", "#ffedd5",
    ),
    "10. Rosa Gaudete / Laetare": (
        "#500724", "#9d174d", "#be185d", "#f59e0b", "#fdf5f8", "#fce7f3",
    ),
}

CHAVES = (
    "cor_escura",
    "cor_principal",
    "cor_hover",
    "cor_destaque",
    "fundo_app",
    "subtitulo_cor",
)


class TestDicionarioDeTemas(unittest.TestCase):
    def test_dez_temas_na_ordem_e_com_cores_exatas(self) -> None:
        self.assertEqual(list(app.TEMAS.keys()), list(PALETAS_ESPERADAS.keys()))
        self.assertEqual(app.TEMA_PADRAO, "1. Bordô Litúrgico (Padrão)")
        for nome, cores in PALETAS_ESPERADAS.items():
            with self.subTest(tema=nome):
                tema = app.TEMAS[nome]
                self.assertEqual(tuple(tema[c] for c in CHAVES), cores)
                self.assertEqual(set(tema.keys()), set(CHAVES))

    def test_padrao_e_bordo_liturgico_dourado(self) -> None:
        padrao = app.TEMAS[app.TEMA_PADRAO]
        self.assertEqual(padrao["cor_escura"], "#450a0a")
        self.assertEqual(padrao["cor_principal"], "#7f1d1d")
        self.assertEqual(padrao["cor_destaque"], "#f59e0b")
        self.assertEqual(padrao["fundo_app"], "#faf8f5")


class TestHelpersDeTema(unittest.TestCase):
    def test_hex_para_rgb(self) -> None:
        self.assertEqual(app._hex_para_rgb("#450a0a"), (69, 10, 10))
        self.assertEqual(app._hex_para_rgb("#f59e0b"), (245, 158, 11))
        self.assertEqual(app._hex_para_rgb("f0f"), (255, 0, 255))
        self.assertEqual(app._hex_para_rgb("invalido"), (15, 23, 42))

    def test_escurecer_hex(self) -> None:
        self.assertEqual(app._escurecer_hex("#f59e0b"), "#d08609")
        self.assertEqual(app._escurecer_hex("#000000"), "#000000")
        self.assertEqual(app._escurecer_hex("#ffffff", 1.0), "#000000")

    def test_css_variaveis_injeta_paleta(self) -> None:
        css = app._css_variaveis_tema(app.TEMAS["2. Azul Mariano"])
        self.assertIn(":root {", css)
        self.assertIn("--pc-cor-escura: #0f172a;", css)
        self.assertIn("--pc-cor-principal: #1e3a8a;", css)
        self.assertIn("--pc-cor-hover: #1d4ed8;", css)
        self.assertIn("--pc-cor-destaque: #f59e0b;", css)
        self.assertIn("--pc-destaque-escuro: #d08609;", css)
        self.assertIn("--pc-fundo-app: #f1f5f9;", css)
        self.assertIn("--pc-subtitulo-cor: #dbeafe;", css)
        self.assertIn("--pc-escura-rgb: 15, 23, 42;", css)
        self.assertIn("--pc-principal-rgb: 30, 58, 138;", css)
        self.assertIn("--pc-destaque-rgb: 245, 158, 11;", css)


class TestCssDosTemas(unittest.TestCase):
    def test_css_do_app_usa_variaveis_do_tema(self) -> None:
        self.assertIn("var(--pc-cor-principal)", app._CSS_TEMA)
        self.assertIn("var(--pc-cor-escura)", app._CSS_TEMA)
        self.assertIn("var(--pc-fundo-app)", app._CSS_TEMA)
        self.assertIn("var(--pc-subtitulo-cor)", app._CSS_TEMA)
        self.assertIn(".st-key-pc_banner", app._CSS_TEMA)
        self.assertIn('[data-testid="stSelectbox"]', app._CSS_TEMA)
        self.assertIn('[data-testid="stSelectboxVirtualDropdown"]', app._CSS_TEMA)
        self.assertIn('[data-testid="stTab"]', app._CSS_TEMA)

    def test_css_do_login_usa_variaveis_do_tema(self) -> None:
        self.assertIn(
            "linear-gradient(135deg, var(--pc-cor-escura) 0%, "
            "var(--pc-cor-principal) 50%, var(--pc-cor-escura) 100%)",
            app._CSS_LOGIN,
        )
        self.assertIn("var(--pc-destaque-rgb)", app._CSS_LOGIN)
        self.assertIn("var(--pc-cor-destaque)", app._CSS_LOGIN)
        self.assertIn("var(--pc-subtitulo-cor)", app._CSS_LOGIN)

    def test_login_tem_retratos_laterais_e_layout_mobile(self) -> None:
        self.assertIn("--pc-login-art-esq", app._CSS_LOGIN)
        self.assertIn("--pc-login-art-dir", app._CSS_LOGIN)
        self.assertIn("@media (max-width: 960px), (max-height: 600px)", app._CSS_LOGIN)
        css_retratos = app._css_retratos_login()
        self.assertIn("data:image/jpeg;base64,", css_retratos)
        self.assertIn("--pc-login-art-display: block;", css_retratos)
        self.assertTrue((app.BASE_DIR / "login_imagens" / "sao_sebastiao.jpg").is_file())
        self.assertTrue((app.BASE_DIR / "login_imagens" / "sao_tarcisio.jpg").is_file())

    def test_emblema_usa_foto_da_capela(self) -> None:
        self.assertIn("var(--pc-emblem-foto", app._CSS)
        self.assertIn("var(--pc-emblem-foto", app._CSS_LOGIN)
        self.assertIn("var(--pc-emblem-icone", app._CSS)
        self.assertIn("var(--pc-emblem-icone", app._CSS_LOGIN)
        self.assertTrue(
            (app.BASE_DIR / "login_imagens" / "capela_sao_sebastiao.jpg").is_file()
        )
        css_emblema = app._css_emblema_capela()
        self.assertIn("data:image/jpeg;base64,", css_emblema)
        self.assertIn("--pc-emblem-icone:none;", css_emblema)


if __name__ == "__main__":
    unittest.main()
