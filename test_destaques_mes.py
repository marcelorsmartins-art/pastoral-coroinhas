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


if __name__ == "__main__":
    unittest.main(verbosity=2)
