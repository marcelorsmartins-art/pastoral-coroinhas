# -*- coding: utf-8 -*-
"""Testes do cartão de aniversariantes e da lista de aniversariantes do mês."""

from __future__ import annotations

import hashlib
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

    def test_dez_modelos_tematicos_e_resolucao(self) -> None:
        self.assertEqual(len(bc.MODELOS_CARTAO), 10)
        self.assertEqual(len(set(bc.MODELOS_CARTAO)), 10)
        esperados = (
            "Bordô Festivo & Balões",
            "Azul Mariano & Luzes Douradas",
            "Rosa Pastel & Flores Delicadas",
            "Dourado Real & Marfim",
            "Verde Esperança & Alegria",
            "Céu Azul & Nuvens Acolhedoras",
            "Roxo Litúrgico & Estrelas",
            "Moderno Branco & Confetes Coloridos",
            "Noite Estrelada & Ouro",
            "Terra & Ouro",
        )
        for indice, trecho in enumerate(esperados, start=1):
            self.assertIn(trecho, bc.MODELOS_CARTAO[indice - 1])
            self.assertEqual(bc.resolver_modelo(indice), indice)
            self.assertEqual(
                bc.resolver_modelo(bc.MODELOS_CARTAO[indice - 1]), indice
            )
        self.assertEqual(bc.resolver_modelo("2"), 2)
        self.assertEqual(bc.resolver_modelo("Azul Mariano"), 2)
        self.assertEqual(bc.resolver_modelo("Rosa Pastel"), 3)
        self.assertEqual(bc.resolver_modelo(99), 1)
        self.assertEqual(bc.resolver_modelo(None), 1)
        self.assertEqual(bc.DIAMETRO_FOTO, 360)
        self.assertEqual(bc.ENQUADRAMENTO_FOTO, (0.5, 0.35))

    def test_mensagens_de_bencao_prontas_e_livre(self) -> None:
        self.assertEqual(len(bc.MENSAGENS_BENCAO), 8)
        self.assertEqual(len(bc.OPCOES_MENSAGEM), 9)
        self.assertEqual(bc.OPCOES_MENSAGEM[-1], bc.OPCAO_MENSAGEM_LIVRE)
        self.assertEqual(
            bc.OPCAO_MENSAGEM_LIVRE, "✍️ Escrever mensagem personalizada"
        )
        frases_esperadas = (
            "Feliz Aniversário! Que São Tarcísio e São Sebastião abençoem sempre a "
            "sua vida e o seu serviço ao altar!",
            "Parabéns! Que Nossa Senhora cubra você com seu manto sagrado e guie "
            "cada passo da sua caminhada de fé.",
            "Feliz Aniversário! Que Jesus seja sempre o seu melhor amigo e encha "
            "seu coração de alegria ao servir no altar.",
            "Parabéns pelo seu dia! Obrigado pelo exemplo, zelo e dedicação à nossa "
            "Pastoral dos Coroinhas. Deus te abençoe!",
            "O Senhor te abençoe e te guarde, ilumine os teus caminhos e te conceda "
            "muita saúde, paz e alegria. Feliz Aniversário!",
            "Feliz Aniversário! Que a luz de Cristo brilhe sempre em você, "
            "fortalecendo sua fé, sua família e sua missão na Igreja.",
            "Muitas bênçãos, saúde e alegrias hoje e sempre! Toda a Pastoral dos "
            "Coroinhas celebra a sua vida. Parabéns!",
            "Que o seu Anjo da Guarda te proteja hoje e em todos os dias da sua "
            "vida. Feliz Aniversário e muitas graças de Deus!",
        )
        for (rotulo, frase), esperada in zip(bc.MENSAGENS_BENCAO, frases_esperadas):
            self.assertEqual(frase, esperada)
            self.assertEqual(bc.resolver_mensagem(rotulo), esperada)
        self.assertEqual(bc.resolver_mensagem(None), bc.FRASE_ANIVERSARIO)
        self.assertEqual(
            bc.resolver_mensagem(bc.MENSAGENS_BENCAO[0][0]), bc.FRASE_ANIVERSARIO
        )
        self.assertEqual(
            bc.resolver_mensagem("Nossa Senhora"), bc.FRASE_NOSSA_SENHORA
        )
        self.assertIn("manto sagrado", bc.FRASE_NOSSA_SENHORA)
        self.assertEqual(
            bc.resolver_mensagem("Curta e alegre"), bc.FRASE_CURTA_ALEGRE
        )
        self.assertIn("alegria", bc.FRASE_CURTA_ALEGRE)
        self.assertEqual(
            bc.resolver_mensagem("Que Deus abençoe sempre a sua vida!"),
            "Que Deus abençoe sempre a sua vida!",
        )
        self.assertEqual(
            bc.resolver_mensagem(bc.OPCAO_MENSAGEM_LIVRE), bc.FRASE_ANIVERSARIO
        )

    def test_foto_circular_360_com_enquadramento_no_rosto(self) -> None:
        foto = Image.new("RGB", (500, 700), (40, 90, 160))
        recorte = bc._foto_circular(foto, bc.DIAMETRO_FOTO)
        self.assertEqual(recorte.size, (360, 360))
        self.assertEqual(recorte.getpixel((0, 0))[3], 0)
        self.assertEqual(recorte.getpixel((180, 180))[3], 255)

    def test_gera_todos_os_10_modelos_distintos(self) -> None:
        foto = Image.new("RGB", (240, 240), (60, 110, 170))
        hashes = set()
        for modelo in range(1, 11):
            imagem, png = bc.gerar_cartao_aniversario(
                "Ana Clara", date(2012, 12, 29), foto=foto, modelo=modelo
            )
            self.assertEqual(imagem.size, (1080, 1080))
            self.assertEqual(imagem.mode, "RGB")
            self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
            hashes.add(hashlib.sha256(imagem.tobytes()).hexdigest())
        self.assertEqual(len(hashes), 10)

    def test_modelo_textual_e_mensagem_personalizada_mudam_a_arte(self) -> None:
        imagem_texto, _ = bc.gerar_cartao_aniversario(
            "Pedro", "2013-01-20", modelo=bc.MODELOS_CARTAO[9],
            mensagem="Que Deus abençoe sempre a sua vida!",
        )
        imagem_numero, _ = bc.gerar_cartao_aniversario(
            "Pedro", "2013-01-20", modelo=10,
            mensagem="Que Deus abençoe sempre a sua vida!",
        )
        imagem_outra, _ = bc.gerar_cartao_aniversario(
            "Pedro", "2013-01-20", modelo=10,
            mensagem=bc.FRASE_CURTA_ALEGRE,
        )
        self.assertEqual(imagem_texto.size, (1080, 1080))
        self.assertEqual(imagem_texto.tobytes(), imagem_numero.tobytes())
        self.assertNotEqual(imagem_numero.tobytes(), imagem_outra.tobytes())


if __name__ == "__main__":
    unittest.main(verbosity=2)
