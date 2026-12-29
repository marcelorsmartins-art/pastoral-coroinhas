# -*- coding: utf-8 -*-
"""Testes do cartão de aniversariantes e da lista de aniversariantes do mês."""

from __future__ import annotations

import io
import tempfile
import unittest
from datetime import date
from pathlib import Path

from PIL import Image, ImageStat

import birthday_card as bc


class TestAniversariantesDoMes(unittest.TestCase):
    def test_filtra_mes_ordena_por_dia_e_marca_semana_atual(self) -> None:
        coroinhas = [
            {"id": 1, "nome": "Fora do Mês", "data_nascimento": "2012-11-30"},
            {"id": 2, "nome": "Bia", "data_nascimento": "2013-12-15"},
            {"id": 3, "nome": "Ana", "data_nascimento": "2012-12-29"},
            {"id": 4, "nome": "Caio", "data_nascimento": "2011-12-31"},
            {"id": 5, "nome": "Duda", "data_nascimento": "2014-12-15"},
            {"id": 6, "nome": "Sem Data"},
            {"id": 7, "nome": "Data Inválida", "data_nascimento": "abc"},
        ]
        # 29/12/2026 é terça; semana atual = 28/12 a 03/01/2027.
        itens = bc.aniversariantes_do_mes(coroinhas, date(2026, 12, 29))
        self.assertEqual([i["coroinha"]["nome"] for i in itens], ["Bia", "Duda", "Ana", "Caio"])
        self.assertEqual([i["dia"] for i in itens], [15, 15, 29, 31])
        self.assertEqual([i["na_semana"] for i in itens], [False, False, True, True])
        self.assertEqual(itens[2]["data_formatada"], "29 de dezembro")
        self.assertEqual(itens[0]["mes"], 12)

    def test_ano_diferente_e_referencia_padrao(self) -> None:
        hoje = date.today()
        coroinhas = [
            {"id": 1, "nome": "Aniversariante", "data_nascimento": date(2010, hoje.month, hoje.day)},
        ]
        itens = bc.aniversariantes_do_mes(coroinhas)
        self.assertEqual(len(itens), 1)
        self.assertTrue(itens[0]["na_semana"])


class TestCartaoAniversario(unittest.TestCase):
    def test_gera_png_1080_festivo_sem_foto(self) -> None:
        imagem, png = bc.gerar_cartao_aniversario("Ana Clara", date(2012, 12, 29))
        self.assertEqual(imagem.size, (1080, 1080))
        self.assertEqual(imagem.mode, "RGB")
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertGreater(len(png), 100_000)
        desvio = ImageStat.Stat(imagem.convert("L")).stddev[0]
        self.assertGreater(desvio, 15)

    def test_gera_com_foto_bytes_e_nome_longo(self) -> None:
        foto = Image.new("RGB", (300, 300), (40, 90, 160))
        for x in range(100, 200):
            for y in range(100, 200):
                foto.putpixel((x, y), (240, 200, 80))
        buffer = io.BytesIO()
        foto.save(buffer, format="JPEG")
        imagem, png = bc.gerar_cartao_aniversario(
            "Maria Clara de Souza Santos Albuquerque", "2014-06-15", foto=buffer.getvalue()
        )
        self.assertEqual(imagem.size, (1080, 1080))
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))

    def test_aceita_caminho_e_avatar_para_nome_vazio(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            caminho = Path(tmp) / "foto.png"
            Image.new("RGB", (200, 200), (30, 140, 90)).save(caminho)
            imagem, png = bc.gerar_cartao_aniversario(
                "Pedro", "2013-01-20", foto=caminho
            )
        self.assertEqual(imagem.size, (1080, 1080))
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))

        imagem2, _ = bc.gerar_cartao_aniversario("", None, foto=None)
        self.assertEqual(imagem2.size, (1080, 1080))

    def test_frase_e_meses(self) -> None:
        self.assertEqual(
            bc.FRASE_ANIVERSARIO,
            "Feliz Aniversário! Que São Tarcísio e São Sebastião abençoem sempre a "
            "sua vida e o seu serviço ao altar!",
        )
        self.assertEqual(bc.formatar_data_aniversario(date(2026, 1, 5)), "05 de janeiro")
        self.assertEqual(bc.formatar_data_aniversario("2012-12-29"), "29 de dezembro")
        self.assertEqual(bc.formatar_data_aniversario(None), "data especial")


if __name__ == "__main__":
    unittest.main(verbosity=2)
