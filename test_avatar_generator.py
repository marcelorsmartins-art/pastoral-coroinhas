# -*- coding: utf-8 -*-
"""Testes do Criador de Avatar de Coroinha (Pillow/PIL)."""

from __future__ import annotations

import io
import tempfile
import unittest
from datetime import date
from pathlib import Path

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
        )
        self.assertEqual(opcoes["estilo"], ag.ESTILOS_GENERO[1])
        self.assertEqual(opcoes["tom_pele"], "Médio Claro")
        self.assertEqual(opcoes["estilo_cabelo"], "Preso/Coque")
        self.assertEqual(opcoes["cor_cabelo"], "Castanho Escuro")
        self.assertEqual(opcoes["vestimenta"], "Túnica Branca com Cordão Verde")
        self.assertEqual(opcoes["expressao"], "Sorriso sereno")
        self.assertTrue(opcoes["cruz"])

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


if __name__ == "__main__":
    unittest.main(verbosity=2)
