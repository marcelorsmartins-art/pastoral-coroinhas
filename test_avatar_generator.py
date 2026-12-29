# -*- coding: utf-8 -*-
"""Testes do Criador de Avatar de Coroinha (Pillow/PIL)."""

from __future__ import annotations

import io
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qs, quote, unquote, urlparse

from PIL import Image, ImageStat

import avatar_generator as ag
import birthday_card as bc
import certificado


class TestAvatarGenerator(unittest.TestCase):
    def test_avatar_padrao_512_rgb_png(self) -> None:
        imagem = ag.gerar_avatar()
        self.assertEqual(imagem.size, (512, 512))
        self.assertEqual(imagem.mode, "RGB")
        # Ilustração colorida e com contraste (não é um quadrado vazio).
        desvio = ImageStat.Stat(imagem.convert("L")).stddev[0]
        self.assertGreater(desvio, 20)
        png = ag.gerar_avatar_png()
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertGreater(len(png), 15_000)
        with Image.open(io.BytesIO(png)) as aberta:
            self.assertEqual(aberta.format, "PNG")
            self.assertEqual(aberta.size, (512, 512))

    def test_fundo_circular_suave_claro_nos_cantos(self) -> None:
        imagem = ag.gerar_avatar()
        # Cantos recebem o fundo pastel suave (tons claros).
        for x, y in ((2, 2), (509, 2), (2, 509), (509, 509)):
            r, g, b = imagem.getpixel((x, y))
            self.assertGreater(r, 200)
            self.assertGreater(g, 210)
            self.assertGreater(b, 200)

    def test_todas_as_opcoes_isoladas_geram_sem_erro_e_diferentes(self) -> None:
        base = ag.gerar_avatar_png(cruz=False)
        self.assertNotEqual(base, ag.gerar_avatar_png(cruz=True))

        casos = []
        for estilo in ag.ESTILOS_GENERO:
            casos.append({"estilo": estilo})
        for pele in ag.TONS_PELE:
            casos.append({"tom_pele": pele})
        for cabelo in ag.ESTILOS_CABELO:
            casos.append({"estilo_cabelo": cabelo})
        for cor in ag.CORES_CABELO:
            casos.append({"cor_cabelo": cor})
        for vest in ag.VESTIMENTAS:
            casos.append({"vestimenta": vest})
        for expressao in ag.EXPRESSOES:
            casos.append({"expressao": expressao})
        casos.append({"usa_oculos": True})

        padrao = ag.OPCOES_PADRAO
        vistos = {ag.gerar_avatar_png(**padrao)}
        for caso in casos:
            opcoes = dict(padrao)
            opcoes.update(caso)
            png = ag.gerar_avatar_png(**opcoes)
            self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
            with Image.open(io.BytesIO(png)) as img:
                self.assertEqual(img.size, (512, 512))
            # Cada opção altera visivelmente o desenho em relação ao padrão
            # (exceto o próprio valor padrão, que já está em ``vistos``).
            if caso and list(caso.values())[0] != padrao[list(caso.keys())[0]]:
                self.assertNotIn(
                    png, vistos, f"Opção não alterou o avatar: {caso}"
                )
                vistos.add(png)

    def test_diferencas_visiveis_entre_variacoes(self) -> None:
        vermelha = ag.gerar_avatar(vestimenta=ag.VESTIMENTAS[0], cruz=False)
        preta = ag.gerar_avatar(vestimenta=ag.VESTIMENTAS[1], cruz=False)
        branca = ag.gerar_avatar(vestimenta=ag.VESTIMENTAS[2], cruz=False)
        self.assertNotEqual(vermelha.tobytes(), preta.tobytes())
        self.assertNotEqual(vermelha.getpixel((150, 470)), preta.getpixel((150, 470)))
        # Batina vermelha tem tom avermelhado nas laterais do torso.
        r, g, b = vermelha.getpixel((150, 470))
        self.assertGreater(r, g + 40)
        self.assertGreater(r, b + 40)
        # Túnica branca é clara nas laterais.
        rb, gb, bb = branca.getpixel((150, 470))
        self.assertGreater(min(rb, gb, bb), 190)

        claro = ag.gerar_avatar(tom_pele="Claro", cruz=False)
        negro = ag.gerar_avatar(tom_pele="Negro", cruz=False)
        self.assertNotEqual(claro.getpixel((256, 240)), negro.getpixel((256, 240)))

        alegre = ag.gerar_avatar(expressao="Sorriso alegre", cruz=False)
        sereno = ag.gerar_avatar(expressao="Sorriso sereno", cruz=False)
        self.assertNotEqual(alegre.tobytes(), sereno.tobytes())

        menino = ag.gerar_avatar(estilo=ag.ESTILOS_GENERO[0], cruz=False)
        menina = ag.gerar_avatar(estilo=ag.ESTILOS_GENERO[1], cruz=False)
        self.assertNotEqual(menino.tobytes(), menina.tobytes())

        sem_oculos = ag.gerar_avatar(usa_oculos=False, cruz=False)
        com_oculos = ag.gerar_avatar(usa_oculos=True, cruz=False)
        self.assertNotEqual(sem_oculos.tobytes(), com_oculos.tobytes())

        # Os seis estilos de cabelo são visualmente distintos entre si.
        cabelos = [
            ag.gerar_avatar(estilo_cabelo=cabelo, cruz=False).tobytes()
            for cabelo in ag.ESTILOS_CABELO
        ]
        self.assertEqual(len(set(cabelos)), len(ag.ESTILOS_CABELO))

    def test_combinacoes_de_cabelo_e_cores(self) -> None:
        for estilo_cabelo in ag.ESTILOS_CABELO:
            for cor in ag.CORES_CABELO:
                with self.subTest(cabelo=estilo_cabelo, cor=cor):
                    imagem = ag.gerar_avatar(
                        estilo_cabelo=estilo_cabelo,
                        cor_cabelo=cor,
                        vestimenta="Túnica Branca com Cordão Roxo",
                        expressao="Sorriso sereno",
                        cruz=False,
                    )
                    self.assertEqual(imagem.size, (512, 512))

    def test_normaliza_aliases_sem_acento_e_valores_invalidos(self) -> None:
        opcoes = ag.normalizar_opcoes(
            estilo="menina",
            tom_pele="medio claro",
            estilo_cabelo="coque",
            cor_cabelo="castanho escuro",
            vestimenta="tunica verde",
            expressao="sereno",
            cruz="sim",
            usa_oculos="sim",
        )
        self.assertEqual(opcoes["estilo"], ag.ESTILOS_GENERO[1])
        self.assertEqual(opcoes["tom_pele"], "Médio Claro")
        self.assertEqual(opcoes["estilo_cabelo"], "Preso/Coque")
        self.assertEqual(opcoes["cor_cabelo"], "Castanho Escuro")
        self.assertEqual(opcoes["vestimenta"], "Túnica Branca com Cordão Verde")
        self.assertEqual(opcoes["expressao"], "Sorriso sereno")
        self.assertTrue(opcoes["cruz"])
        self.assertTrue(opcoes["usa_oculos"])

        # Aliases dos novos estilos de cabelo.
        self.assertEqual(
            ag.normalizar_opcoes(estilo_cabelo="longo")["estilo_cabelo"],
            "Comprido Liso",
        )
        self.assertEqual(
            ag.normalizar_opcoes(estilo_cabelo="comprido cacheado")["estilo_cabelo"],
            "Comprido Encaracolado",
        )
        self.assertEqual(
            ag.normalizar_opcoes(estilo_cabelo="cacheado")["estilo_cabelo"],
            "Cacheado Médio",
        )
        self.assertEqual(
            ag.normalizar_opcoes(estilo_cabelo="tranças")["estilo_cabelo"],
            "Com Tranças",
        )

        invalidos = ag.normalizar_opcoes(
            estilo="inexistente",
            tom_pele="",
            estilo_cabelo=None,
            cor_cabelo="azul",
            vestimenta="xyz",
            expressao=None,
            cruz="nao",
        )
        self.assertEqual(invalidos, {**ag.OPCOES_PADRAO, "cruz": False})
        self.assertEqual(ag.gerar_avatar(estilo="???").size, (512, 512))
        self.assertFalse(ag.normalizar_opcoes(usa_oculos="nao")["usa_oculos"])
        self.assertTrue(ag.normalizar_opcoes(usa_oculos=True)["usa_oculos"])

    def test_tamanho_personalizado_e_salvar_avatar(self) -> None:
        imagem = ag.gerar_avatar(estilo="Menino", tamanho=256)
        self.assertEqual(imagem.size, (256, 256))
        with tempfile.TemporaryDirectory() as tmp:
            destino = Path(tmp) / "sub" / "avatar.png"
            caminho = ag.salvar_avatar(destino, estilo="Menina", cor_cabelo="Ruivo")
            self.assertEqual(caminho, str(destino))
            self.assertTrue(destino.is_file())
            with Image.open(destino) as aberta:
                self.assertEqual((aberta.format, aberta.size), ("PNG", (512, 512)))

    def test_avatar_funciona_no_cartao_de_aniversario_e_no_certificado(self) -> None:
        png = ag.gerar_avatar_png(
            estilo=ag.ESTILOS_GENERO[1],
            tom_pele="Pardo",
            estilo_cabelo="Cacheado",
            cor_cabelo="Preto",
            vestimenta=ag.VESTIMENTAS[4],
            expressao="Sorriso alegre",
            cruz=True,
        )
        imagem_cartao, png_cartao = bc.gerar_cartao_aniversario(
            "Ana Clara", date(2012, 12, 29), foto=png
        )
        self.assertEqual(imagem_cartao.size, (1080, 1080))
        self.assertTrue(png_cartao.startswith(b"\x89PNG\r\n\x1a\n"))

        pdf = certificado.gerar_certificado_pdf(
            "Ana Clara", 12, None, foto=png, data_emissao=date(2026, 12, 29)
        )
        self.assertTrue(pdf.startswith(b"%PDF-"))
        self.assertGreater(len(pdf), 60_000)


class TestAvatar3DIa(unittest.TestCase):
    def _kwargs_base(self) -> dict:
        return {
            "genero": "Menino (Coroinha)",
            "tom_pele": "Claro",
            "cor_cabelo": "Preto",
            "estilo_cabelo": "Curto",
            "vestimenta": "Batina Vermelha com Sobrepeliz Branca",
            "expressao": "Sorriso alegre",
            "com_cruz": False,
            "usa_oculos": False,
        }

    def test_prompt_exato_com_oculos_e_cruz(self) -> None:
        prompt = ag.montar_prompt_avatar_3d(
            "Menino (Coroinha)",
            "Claro",
            "Preto",
            "Curto",
            "Batina Vermelha com Sobrepeliz Branca",
            "Sorriso alegre",
            True,
            True,
        )
        esperado = (
            "Cute 3D Disney Pixar style animated character portrait of a friendly "
            "Catholic altar server boy, fair light skin, short neat hair in black "
            "color, wearing cute round glasses, wearing a traditional red Catholic "
            "altar server cassock with a crisp white lace surplice, big cheerful "
            "warm smile, wearing a small wooden and gold cross pendant, soft warm "
            "church sanctuary lighting, 3D render, vibrant colors, expressive big "
            "eyes, high detail, clean soft pastel background, no text, no watermark"
        )
        self.assertEqual(prompt, esperado)

    def test_prompt_sem_oculos_e_sem_cruz_nao_deixa_vazios(self) -> None:
        prompt = ag.montar_prompt_avatar_3d(**self._kwargs_base())
        self.assertNotIn("glasses", prompt)
        self.assertNotIn("cross pendant", prompt)
        self.assertNotIn(", ,", prompt)
        self.assertNotIn("  ", prompt)
        self.assertNotIn("None", prompt)
        # As demais partes do template continuam presentes e na mesma ordem.
        self.assertIn("Catholic altar server boy, fair light skin", prompt)
        self.assertTrue(
            prompt.endswith(
                "soft warm church sanctuary lighting, 3D render, vibrant colors, "
                "expressive big eyes, high detail, clean soft pastel background, "
                "no text, no watermark"
            )
        )

    def test_traducoes_de_todas_as_opcoes_no_prompt(self) -> None:
        casos = [
            ({"genero": "Menino (Coroinha)"}, "boy"),
            ({"genero": "Menina (Cerimoniária/Coroinha)"}, "girl"),
            ({"tom_pele": "Claro"}, "fair light skin"),
            ({"tom_pele": "Médio Claro"}, "warm light olive skin"),
            ({"tom_pele": "Pardo"}, "medium tan brown skin"),
            ({"tom_pele": "Moreno"}, "rich warm brown skin"),
            ({"tom_pele": "Negro"}, "deep dark brown skin"),
            ({"estilo_cabelo": "Curto"}, "short neat hair"),
            ({"estilo_cabelo": "Comprido Liso"}, "long straight hair"),
            (
                {"estilo_cabelo": "Comprido Encaracolado"},
                "long curly voluminous hair",
            ),
            ({"estilo_cabelo": "Cacheado Médio"}, "medium bouncy curly hair"),
            ({"estilo_cabelo": "Com Tranças"}, "braided hair"),
            ({"estilo_cabelo": "Preso/Coque"}, "hair tied in a neat bun"),
            ({"cor_cabelo": "Preto"}, "in black color"),
            ({"cor_cabelo": "Castanho Escuro"}, "in dark brown color"),
            ({"cor_cabelo": "Castanho Claro"}, "in light brown color"),
            ({"cor_cabelo": "Loiro"}, "in blonde color"),
            ({"cor_cabelo": "Ruivo"}, "in auburn red color"),
            (
                {"vestimenta": "Batina Vermelha com Sobrepeliz Branca"},
                "wearing a traditional red Catholic altar server cassock with a "
                "crisp white lace surplice",
            ),
            (
                {"vestimenta": "Batina Preta com Sobrepeliz Branca"},
                "wearing a traditional black Catholic altar server cassock with a "
                "crisp white surplice",
            ),
            (
                {"vestimenta": "Túnica Branca com Cordão Dourado"},
                "wearing a white altar server alb tied with a golden cincture",
            ),
            (
                {"vestimenta": "Túnica Branca com Cordão Verde"},
                "wearing a white altar server alb tied with a green cincture",
            ),
            (
                {"vestimenta": "Túnica Branca com Cordão Roxo"},
                "wearing a white altar server alb tied with a purple cincture",
            ),
            ({"expressao": "Sorriso alegre"}, "big cheerful warm smile"),
            ({"expressao": "Sorriso sereno"}, "gentle peaceful smile"),
            ({"usa_oculos": True}, "wearing cute round glasses"),
            ({"com_cruz": True}, "wearing a small wooden and gold cross pendant"),
        ]
        for mudanca, esperado in casos:
            with self.subTest(mudanca=mudanca):
                kwargs = self._kwargs_base()
                kwargs.update(mudanca)
                prompt = ag.montar_prompt_avatar_3d(**kwargs)
                self.assertIn(esperado, prompt)

        # Aceita aliases (sem acento / em inglês) e cai no padrão se inválido.
        prompt_alias = ag.montar_prompt_avatar_3d(
            "girl", "moreno", "ruivo", "trancas", "tunica roxa", "sereno", True, True
        )
        self.assertIn("Catholic altar server girl", prompt_alias)
        self.assertIn("rich warm brown skin", prompt_alias)
        self.assertIn("braided hair in auburn red color", prompt_alias)
        self.assertIn("purple cincture", prompt_alias)
        self.assertIn("gentle peaceful smile", prompt_alias)
        self.assertIn("wooden and gold cross pendant", prompt_alias)

    def test_gerar_avatar_3d_monta_url_e_retorna_imagem_512(self) -> None:
        buffer = io.BytesIO()
        Image.new("RGB", (640, 480), (200, 150, 120)).save(buffer, format="JPEG")
        resposta = mock.Mock(status_code=200, content=buffer.getvalue())
        with (
            mock.patch.object(ag.requests, "get", return_value=resposta) as mock_get,
            mock.patch.object(ag.random, "randint", return_value=987654321),
        ):
            imagem = ag.gerar_avatar_3d_ia(
                "Menina (Cerimoniária/Coroinha)",
                "Pardo",
                "Ruivo",
                "Comprido Encaracolado",
                "Túnica Branca com Cordão Roxo",
                "Sorriso sereno",
                True,
                True,
            )

        self.assertEqual(imagem.size, (512, 512))
        self.assertEqual(imagem.mode, "RGB")
        mock_get.assert_called_once()
        url = mock_get.call_args.args[0]
        self.assertEqual(mock_get.call_args.kwargs["timeout"], 30)
        self.assertEqual(ag.TIMEOUT_AVATAR_3D, 30)

        partes = urlparse(url)
        self.assertEqual(partes.scheme, "https")
        self.assertEqual(partes.netloc, "image.pollinations.ai")
        prompt = ag.montar_prompt_avatar_3d(
            "Menina (Cerimoniária/Coroinha)",
            "Pardo",
            "Ruivo",
            "Comprido Encaracolado",
            "Túnica Branca com Cordão Roxo",
            "Sorriso sereno",
            True,
            True,
        )
        self.assertEqual(unquote(partes.path), f"/prompt/{prompt}")
        self.assertNotIn(" ", url)
        self.assertIn(quote("wearing cute round glasses", safe=""), partes.path)
        self.assertEqual(
            parse_qs(partes.query),
            {
                "width": ["512"],
                "height": ["512"],
                "nologo": ["true"],
                "seed": ["987654321"],
            },
        )

    def test_gerar_avatar_3d_erros_amigaveis(self) -> None:
        kwargs = {
            "genero": "Menino (Coroinha)",
            "tom_pele": "Médio Claro",
            "cor_cabelo": "Castanho Escuro",
            "estilo_cabelo": "Curto",
            "vestimenta": "Batina Vermelha com Sobrepeliz Branca",
            "expressao": "Sorriso alegre",
            "com_cruz": True,
            "usa_oculos": False,
        }
        cenarios = [
            ("timeout", ag.requests.Timeout("demorou")),
            ("conexao", ag.requests.ConnectionError("sem internet")),
        ]
        with mock.patch.object(ag.random, "randint", return_value=1):
            for nome, erro in cenarios:
                with self.subTest(cenario=nome):
                    with mock.patch.object(ag.requests, "get", side_effect=erro):
                        with self.assertRaises(ag.ErroAvatarIA) as ctx:
                            ag.gerar_avatar_3d_ia(**kwargs)
                    mensagem = str(ctx.exception).lower()
                    self.assertIn("tente novamente", mensagem)
                    self.assertIn("modo rápido", mensagem)
                    self.assertIn("ilustração rápida", mensagem)

            respostas_ruins = [
                ("http_503", mock.Mock(status_code=503, content=b"")),
                ("vazia", mock.Mock(status_code=200, content=b"")),
                ("nao_imagem", mock.Mock(status_code=200, content=b"<html>erro</html>")),
            ]
            for nome, resposta in respostas_ruins:
                with self.subTest(cenario=nome):
                    with mock.patch.object(ag.requests, "get", return_value=resposta):
                        with self.assertRaises(ag.ErroAvatarIA) as ctx:
                            ag.gerar_avatar_3d_ia(**kwargs)
                    mensagem = str(ctx.exception).lower()
                    self.assertIn("tente novamente", mensagem)
                    self.assertIn("modo rápido", mensagem)

            # Timeout realmente configurado na chamada HTTP.
            buffer = io.BytesIO()
            Image.new("RGB", (512, 512), (10, 20, 30)).save(buffer, format="PNG")
            resposta_ok = mock.Mock(status_code=200, content=buffer.getvalue())
            with mock.patch.object(
                ag.requests, "get", return_value=resposta_ok
            ) as mock_get:
                ag.gerar_avatar_3d_ia(**kwargs)
            self.assertEqual(mock_get.call_args.kwargs["timeout"], 30)

    def test_requirements_inclui_requests(self) -> None:
        conteudo = Path(__file__).with_name("requirements.txt").read_text(encoding="utf-8")
        linhas = [linha.strip().lower() for linha in conteudo.splitlines()]
        self.assertIn("requests", linhas)


if __name__ == "__main__":
    unittest.main(verbosity=2)
