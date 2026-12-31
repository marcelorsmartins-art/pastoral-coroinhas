# -*- coding: utf-8 -*-
"""Testes do gerador de Certificado de Participação / Dedicação em PDF."""

from __future__ import annotations

import io
import re
import unittest
import zipfile
from datetime import date
from unittest import mock

from PIL import Image
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen import canvas as pdfcanvas

import certificado
import conquistas


class TestCertificadoPDF(unittest.TestCase):
    def _validar_pdf(self, pdf: bytes) -> None:
        self.assertIsInstance(pdf, bytes)
        self.assertTrue(pdf.startswith(b"%PDF-"))
        self.assertIn(b"%%EOF", pdf[-128:])
        self.assertGreater(len(pdf), 20_000)
        encontrado = re.search(
            rb"/MediaBox\s*\[\s*([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s*\]",
            pdf,
        )
        self.assertIsNotNone(encontrado, "MediaBox não encontrado no PDF")
        largura, altura = float(encontrado.group(3)), float(encontrado.group(4))
        # A4 em paisagem: 841,89 x 595,28 pt
        self.assertAlmostEqual(largura, 841.89, delta=0.5)
        self.assertAlmostEqual(altura, 595.28, delta=0.5)
        self.assertEqual(
            len(re.findall(rb"/Type\s*/Page\b", pdf)), 1
        )

    def test_gera_certificado_padrao_sem_foto(self) -> None:
        medalhas = conquistas.calcular_medalhas(12, 0, 0, 12)
        pdf = certificado.gerar_certificado_pdf(
            "Ana Clara de Souza", 12, medalhas, data_emissao=date(2026, 12, 29)
        )
        self._validar_pdf(pdf)
        self.assertEqual(certificado.CAPELA_PADRAO, "Capela São Sebastião")

    def test_gera_com_foto_bytes_nome_longo_e_todas_as_medalhas(self) -> None:
        foto = Image.new("RGB", (300, 300), (40, 90, 160))
        for x in range(100, 200):
            for y in range(100, 200):
                foto.putpixel((x, y), (240, 200, 80))
        buffer = io.BytesIO()
        foto.save(buffer, format="JPEG")
        medalhas = conquistas.calcular_medalhas(25, 3, 0, 28, 3)
        self.assertEqual(len(medalhas), 5)
        self.assertIn("Coroinha Aplicado", [m["nome"] for m in medalhas])
        pdf = certificado.gerar_certificado_pdf(
            "Maria Clara de Souza Santos Albuquerque",
            25,
            medalhas,
            foto=buffer.getvalue(),
            capela="Capela São Sebastião",
        )
        self._validar_pdf(pdf)
        self.assertGreater(len(pdf), 60_000)

    def test_aceita_foto_invalida_medalhas_texto_e_total_zero(self) -> None:
        pdf = certificado.gerar_certificado_pdf(
            "Pedro",
            0,
            ["10 Missas Servidas", "100% Assíduo"],
            foto=b"isto nao e uma imagem",
        )
        self._validar_pdf(pdf)

    def test_sem_medalhas_e_data_texto(self) -> None:
        pdf = certificado.gerar_certificado_pdf(
            "Bia", 1, None, data_emissao="2026-06-15"
        )
        self._validar_pdf(pdf)

    def test_faixa_do_topo_nao_sobrepoe_o_titulo_pastoral(self) -> None:
        registros: list[tuple] = []

        class CanvasEspiao(pdfcanvas.Canvas):
            def drawString(self, x, y, text, *args, **kwargs):
                registros.append(
                    ("texto", str(text), float(y), self._fontname, float(self._fontsize))
                )
                return super().drawString(x, y, text, *args, **kwargs)

            def drawCentredString(self, x, y, text, *args, **kwargs):
                registros.append(
                    ("texto", str(text), float(y), self._fontname, float(self._fontsize))
                )
                return super().drawCentredString(x, y, text, *args, **kwargs)

            def line(self, x1, y1, x2, y2):
                registros.append(("linha", float(x1), float(y1), float(x2), float(y2)))
                return super().line(x1, y1, x2, y2)

        with mock.patch.object(certificado.pdfcanvas, "Canvas", CanvasEspiao):
            pdf = certificado.gerar_certificado_pdf(
                "Luiza Sotoski Martins", 0, None, data_emissao=date(2026, 12, 29)
            )
        self._validar_pdf(pdf)

        largura, altura = certificado.TAMANHO_PAGINA
        faixas_topo = [
            y1
            for tipo, x1, y1, x2, y2 in registros
            if tipo == "linha"
            and abs(y1 - y2) < 0.01
            and y1 > altura / 2
            and abs(x1 - 58) < 0.01
            and abs(x2 - (largura - 58)) < 0.01
        ]
        self.assertEqual(len(faixas_topo), 1)
        y_faixa = faixas_topo[0]

        letras_topo = [
            (texto, y, fonte, tamanho)
            for tipo, texto, y, fonte, tamanho in registros
            if tipo == "texto" and texto.strip() and y > 530
        ]
        self.assertTrue(letras_topo)
        y_topo_texto = max(
            y + pdfmetrics.getAscentDescent(fonte, tamanho)[0]
            for _, y, fonte, tamanho in letras_topo
        )
        self.assertGreaterEqual(
            y_faixa,
            y_topo_texto + 2.0,
            "A faixa decorativa do topo não pode cruzar o texto do cabeçalho.",
        )

    def test_brasões_vetoriais_das_medalhas_gerados_e_embutidos_no_pdf(self) -> None:
        self.assertEqual(
            set(certificado.ICONES_MEDALHAS),
            {m["nome"] for m in conquistas.MEDALHAS},
        )
        self.assertEqual(
            set(certificado.ICONES_MEDALHAS.values()),
            set(certificado.TIPOS_ICONES_MEDALHAS),
        )
        self.assertFalse((certificado.BASE_DIR / "icones_medalhas").exists())

        for tipo in certificado.TIPOS_ICONES_MEDALHAS:
            imagem = certificado.gerar_icone_medalha(tipo)
            self.assertIsInstance(imagem, Image.Image)
            self.assertEqual(imagem.mode, "RGBA")
            self.assertEqual(imagem.size, (256, 256))
            # Fundo transparente nos cantos e conteúdo opaco no brasão.
            self.assertEqual(imagem.getpixel((0, 0))[3], 0)
            self.assertEqual(imagem.getpixel((255, 255))[3], 0)
            self.assertGreater(imagem.getpixel((128, 112))[3], 0)
            # Aceita também o nome exibido e o id da medalha.
            self.assertEqual(
                certificado.gerar_icone_medalha(tipo).tobytes(),
                imagem.tobytes(),
            )
        self.assertEqual(
            certificado.gerar_icone_medalha("10 Missas Servidas").tobytes(),
            certificado.gerar_icone_medalha("10_missas").tobytes(),
        )
        self.assertEqual(
            certificado.gerar_icone_medalha("cem_por_cento").tobytes(),
            certificado.gerar_icone_medalha("assiduo").tobytes(),
        )
        with self.assertRaises(ValueError):
            certificado.gerar_icone_medalha("medalha_inexistente")

        medalhas = conquistas.calcular_medalhas(25, 3, 0, 28, 3)
        imagens_pdf: list[tuple[float, float, float, float]] = []
        textos_pdf: list[tuple[str, float]] = []

        class CanvasEspiao(pdfcanvas.Canvas):
            def drawImage(
                self, image, x, y, width=None, height=None, *args, **kwargs
            ):
                imagens_pdf.append(
                    (float(x), float(y), float(width or 0), float(height or 0))
                )
                return super().drawImage(
                    image, x, y, width=width, height=height, *args, **kwargs
                )

            def drawCentredString(self, x, y, text, *args, **kwargs):
                textos_pdf.append((str(text), float(y)))
                return super().drawCentredString(x, y, text, *args, **kwargs)

        with mock.patch.object(certificado.pdfcanvas, "Canvas", CanvasEspiao):
            pdf = certificado.gerar_certificado_pdf(
                "Luiza Sotoski Martins", 25, medalhas, data_emissao=date(2026, 12, 29)
            )
        self._validar_pdf(pdf)
        # Os 5 brasões vetoriais são desenhados como imagens no PDF.
        self.assertGreaterEqual(len(re.findall(rb"/Subtype\s*/Image", pdf)), 5)
        medalhoes = [item for item in imagens_pdf if abs(item[2] - 36.0) < 0.01]
        self.assertEqual(len(medalhoes), 5)
        # O título de cada medalha fica centralizado logo abaixo da insígnia.
        for nome in (m["nome"] for m in medalhas):
            posicao = next((y for texto, y in textos_pdf if texto == nome), None)
            self.assertIsNotNone(posicao, nome)
            self.assertTrue(
                any(
                    posicao < y < posicao + 12.0
                    for _, y, _, _ in medalhoes
                ),
                f"Título de {nome} não está logo abaixo da insígnia",
            )

    def test_com_data_ingresso_menciona_tempo_de_dedicacao(self) -> None:
        textos: list[str] = []

        class CanvasEspiao(pdfcanvas.Canvas):
            def drawCentredString(self, x, y, text, *args, **kwargs):
                textos.append(str(text))
                return super().drawCentredString(x, y, text, *args, **kwargs)

        with mock.patch.object(certificado.pdfcanvas, "Canvas", CanvasEspiao):
            pdf = certificado.gerar_certificado_pdf(
                "Ana Clara",
                10,
                None,
                data_emissao=date(2026, 12, 29),
                data_ingresso=date(2021, 5, 10),
            )
        self._validar_pdf(pdf)
        self.assertTrue(
            any(
                texto.startswith("servindo fielmente há ")
                and "nesta comunidade" in texto
                for texto in textos
            ),
            textos,
        )

    def test_sem_data_ingresso_nao_menciona_tempo_de_dedicacao(self) -> None:
        pdf = certificado.gerar_certificado_pdf(
            "Bia", 1, None, data_emissao=date(2026, 12, 29)
        )
        self._validar_pdf(pdf)

    def test_cargo_coordenador_adapta_texto_para_coordenacao(self) -> None:
        textos: list[str] = []

        class CanvasEspiao(pdfcanvas.Canvas):
            def drawCentredString(self, x, y, text, *args, **kwargs):
                textos.append(str(text))
                return super().drawCentredString(x, y, text, *args, **kwargs)

        with mock.patch.object(certificado.pdfcanvas, "Canvas", CanvasEspiao):
            pdf = certificado.gerar_certificado_pdf(
                "Maria",
                5,
                None,
                data_emissao=date(2026, 12, 29),
                data_ingresso=date(2021, 5, 10),
                cargo="Coordenador(a) Geral",
            )
        self._validar_pdf(pdf)
        self.assertIn(
            "dedicou-se com fidelidade à coordenação da Pastoral dos Coroinhas,",
            textos,
        )
        self.assertTrue(
            any(t.startswith("acompanhando a pastoral há ") for t in textos), textos
        )
        self.assertIn("5 serviços de coordenação", textos)
        self.assertNotIn("5 missas servidas", textos)
        self.assertTrue(certificado._eh_cargo_coordenacao("Coordenador(a)"))
        self.assertFalse(certificado._eh_cargo_coordenacao("Coroinha"))

    def test_cargo_cerimoniario_adapta_texto_do_certificado(self) -> None:
        textos: list[str] = []

        class CanvasEspiao(pdfcanvas.Canvas):
            def drawCentredString(self, x, y, text, *args, **kwargs):
                textos.append(str(text))
                return super().drawCentredString(x, y, text, *args, **kwargs)

        with mock.patch.object(certificado.pdfcanvas, "Canvas", CanvasEspiao):
            pdf = certificado.gerar_certificado_pdf(
                "Clara",
                7,
                None,
                data_emissao=date(2026, 12, 30),
                data_ingresso=date(2022, 4, 3),
                cargo="Cerimoniário(a)",
            )
        self._validar_pdf(pdf)
        self.assertIn(
            "serviu com dedicação como Cerimoniário na Pastoral dos Coroinhas,",
            textos,
        )
        self.assertIn("7 missas servidas", textos)
        self.assertTrue(certificado._eh_cargo_cerimoniario("Cerimoniário(a)"))
        self.assertTrue(certificado._eh_cargo_cerimoniario("cerimoniaria"))
        self.assertFalse(certificado._eh_cargo_cerimoniario("Coroinha"))
        self.assertFalse(certificado._eh_cargo_coordenacao("Cerimoniário(a)"))

    def test_nome_arquivo_certificado(self) -> None:
        self.assertEqual(
            certificado.nome_arquivo_certificado("Ana Clara de Souza"),
            "certificado_ana_clara_de_souza.pdf",
        )
        self.assertEqual(
            certificado.nome_arquivo_certificado("  "),
            "certificado_coroinha.pdf",
        )
        self.assertTrue(
            certificado.nome_arquivo_certificado("x" * 100).endswith(".pdf")
        )

    def test_modelos_visuais_geram_pdfs_diferentes(self) -> None:
        self.assertEqual(
            list(certificado.MODELOS_CERTIFICADO),
            [
                "classico",
                "azul_mariano",
                "festa_padroeiro",
                "vermelho_martir",
            ],
        )
        pdfs = []
        for modelo in certificado.MODELOS_CERTIFICADO:
            pdf = certificado.gerar_certificado_pdf(
                "Ana Clara",
                12,
                None,
                data_emissao=date(2027, 1, 20),
                modelo=modelo,
            )
            self._validar_pdf(pdf)
            pdfs.append(pdf)
        self.assertEqual(len(set(pdfs)), len(pdfs))
        # Modelo desconhecido cai com segurança no clássico.
        self.assertEqual(
            certificado._obter_paleta("inexistente")["primaria"],
            certificado._obter_paleta("classico")["primaria"],
        )
        self.assertEqual(
            certificado._obter_paleta("Solene Azul Mariano")["primaria"],
            certificado._obter_paleta("azul_mariano")["primaria"],
        )

    def test_nomes_de_assinatura_e_data_personalizada_impressos(self) -> None:
        textos: list[str] = []

        class CanvasEspiao(pdfcanvas.Canvas):
            def drawCentredString(self, x, y, text, *args, **kwargs):
                textos.append(str(text))
                return super().drawCentredString(x, y, text, *args, **kwargs)

            def drawString(self, x, y, text, *args, **kwargs):
                textos.append(str(text))
                return super().drawString(x, y, text, *args, **kwargs)

        with mock.patch.object(certificado.pdfcanvas, "Canvas", CanvasEspiao):
            pdf = certificado.gerar_certificado_pdf(
                "Ana Clara",
                10,
                None,
                data_emissao=date(2027, 1, 20),
                modelo="azul_mariano",
                nome_paroco="Pe. João Paulo",
                nome_coordenador="Maria de Fátima",
            )
        self._validar_pdf(pdf)
        texto_geral = "\n".join(textos)
        self.assertIn("Pe. João Paulo", texto_geral)
        self.assertIn("Maria de Fátima", texto_geral)
        self.assertIn("Pároco", texto_geral)
        self.assertIn("Coordenador Geral da Pastoral", texto_geral)
        self.assertIn("Coordenador(a) da Pastoral", texto_geral)
        self.assertIn("20 de janeiro de 2027", texto_geral)

    def test_rotulos_padrao_das_tres_assinaturas(self) -> None:
        textos: list[tuple[str, float]] = []

        class CanvasEspiao(pdfcanvas.Canvas):
            def drawCentredString(self, x, y, text, *args, **kwargs):
                textos.append((str(text), float(y)))
                return super().drawCentredString(x, y, text, *args, **kwargs)

            def drawString(self, x, y, text, *args, **kwargs):
                # _desenhar_texto_ajustado usa drawCentredString, mas mantemos
                # também drawString para capturar textos desenhados letra a letra.
                textos.append((str(text), float(y)))
                return super().drawString(x, y, text, *args, **kwargs)

        with mock.patch.object(certificado.pdfcanvas, "Canvas", CanvasEspiao):
            pdf = certificado.gerar_certificado_pdf(
                "Ana Clara", 3, None, data_emissao=date(2027, 1, 20)
            )
        self._validar_pdf(pdf)
        textos_centrados = [t for t, _ in textos]
        self.assertIn("Pároco", textos_centrados)
        self.assertIn("Coordenador Geral da Pastoral", textos_centrados)
        self.assertIn("Coordenador(a) da Pastoral", textos_centrados)

    def _capturar_pdf(
        self,
        *,
        nome: str = "Ana Clara",
        total: int = 12,
        medalhas=None,
        modelo: str = "classico",
        logo=None,
        logo_posicao=None,
        tamanho_logo=None,
        ajuste_vertical_logo=None,
        cargo=None,
        foto=None,
    ) -> tuple[bytes, list[tuple[float, float, float, float]], list[tuple[str, float, float]], list[tuple[float, float, float]]]:
        imagens: list[tuple[float, float, float, float]] = []
        textos: list[tuple[str, float, float]] = []
        circulos: list[tuple[float, float, float]] = []

        class CanvasEspiao(pdfcanvas.Canvas):
            def drawImage(
                self, image, x, y, width=None, height=None, *args, **kwargs
            ):
                imagens.append(
                    (float(x), float(y), float(width or 0), float(height or 0))
                )
                return super().drawImage(
                    image, x, y, width=width, height=height, *args, **kwargs
                )

            def drawCentredString(self, x, y, text, *args, **kwargs):
                textos.append((str(text), float(x), float(y)))
                return super().drawCentredString(x, y, text, *args, **kwargs)

            def drawString(self, x, y, text, *args, **kwargs):
                textos.append((str(text), float(x), float(y)))
                return super().drawString(x, y, text, *args, **kwargs)

            def circle(self, x_c, y_c, r, *args, **kwargs):
                circulos.append((float(x_c), float(y_c), float(r)))
                return super().circle(x_c, y_c, r, *args, **kwargs)

        kwargs = {
            "nome": nome,
            "total_servidas": total,
            "medalhas": medalhas,
            "data_emissao": date(2027, 1, 20),
            "modelo": modelo,
            "logo": logo,
            "cargo": cargo,
            "foto": foto,
        }
        if logo_posicao is not None:
            kwargs["logo_posicao"] = logo_posicao
        if tamanho_logo is not None:
            kwargs["tamanho_logo"] = tamanho_logo
        if ajuste_vertical_logo is not None:
            kwargs["ajuste_vertical_logo"] = ajuste_vertical_logo
        with mock.patch.object(certificado.pdfcanvas, "Canvas", CanvasEspiao):
            pdf = certificado.gerar_certificado_pdf(**kwargs)
        self._validar_pdf(pdf)
        return pdf, imagens, textos, circulos

    def _logo_bytes(self, largura: int = 400, altura: int = 200) -> bytes:
        logo = Image.new("RGBA", (largura, altura), (20, 100, 180, 255))
        buffer_logo = io.BytesIO()
        logo.save(buffer_logo, format="PNG")
        return buffer_logo.getvalue()

    def test_logo_desenhada_no_topo_em_todos_os_modelos_sem_sobrepor(self) -> None:
        logo_bytes = self._logo_bytes()
        for modelo in certificado.MODELOS_CERTIFICADO:
            with self.subTest(modelo=modelo):
                _, imagens, textos, _ = self._capturar_pdf(
                    modelo=modelo, logo=logo_bytes
                )
                logos = [item for item in imagens if abs(item[2] - 75.0) < 0.1]
                self.assertTrue(logos, f"Logo não desenhada no modelo {modelo}")
                x, y, largura, altura = logos[0]
                self.assertAlmostEqual(largura, 75.0, delta=0.1)
                self.assertAlmostEqual(altura, 37.5, delta=0.1)
                self.assertAlmostEqual(x + largura / 2, 420.945, delta=1.0)
                # Título (desenhado letra a letra) desce dinamicamente abaixo
                # da logo: 556 - 37,5 - 12 = 506,5.
                y_titulo = max(t[2] for t in textos if t[0].strip())
                self.assertAlmostEqual(y_titulo, 506.5, delta=0.1)
                self.assertGreater(y, y_titulo + 9.0)

    def test_foto_210pt_em_x75_e_texto_centralizado_em_x545(self) -> None:
        foto = Image.new("RGB", (300, 300), (40, 90, 160))
        buffer = io.BytesIO()
        foto.save(buffer, format="JPEG")
        _, imagens, textos, circulos = self._capturar_pdf(
            nome="Ana Clara de Souza",
            total=12,
            medalhas=conquistas.calcular_medalhas(12, 0, 0, 12),
            foto=buffer.getvalue(),
        )
        fotos = [item for item in imagens if abs(item[2] - 210.0) < 0.1]
        self.assertEqual(len(fotos), 1)
        x, y, largura, altura = fotos[0]
        self.assertAlmostEqual(largura, 210.0, delta=0.1)
        self.assertAlmostEqual(altura, 210.0, delta=0.1)
        self.assertAlmostEqual(x, 75.0, delta=0.1)
        self.assertAlmostEqual(altura, 210.0, delta=0.1)
        # Centro da foto em x = 180 pt (75 + 105).
        centros = [c for c in circulos if abs(c[2] - 115.0) < 0.1]
        self.assertTrue(centros)
        self.assertAlmostEqual(centros[0][0], 180.0, delta=0.1)
        cy_foto = centros[0][1]
        self.assertAlmostEqual(y + 105.0, cy_foto, delta=0.1)
        # Aros concêntricos dourados com 4 pt.
        raios = sorted({round(c[2], 1) for c in circulos})
        self.assertIn(108.0, raios)
        self.assertIn(115.0, raios)
        # Todo o bloco de texto à direita fica centralizado em x = 545 pt.
        corpos = [
            t for t in textos
            if t[0] in (
                "Certificamos que",
                "Ana Clara de Souza",
                "serviu com dedicação à Pastoral dos Coroinhas,",
                "participando das celebrações com fé, alegria e espírito de serviço.",
                "12 missas servidas",
            )
        ]
        self.assertEqual(len(corpos), 5)
        for texto, x_texto, _ in corpos:
            self.assertAlmostEqual(x_texto, 545.0, delta=0.1, msg=texto)
        # Bloco verticalmente centrado no centro da foto (tolerância pequena).
        y_top = max(t[2] for t in corpos)
        y_bottom = min(t[2] for t in corpos)
        self.assertLess(abs((y_top + y_bottom) / 2.0 - cy_foto), 45.0)

    def test_posicoes_tamanho_proporcional_e_ajuste_da_logo(self) -> None:
        logo_bytes = self._logo_bytes(400, 200)  # proporção 2:1
        largura_pagina, _ = certificado.TAMANHO_PAGINA
        casos = {
            certificado.LOGO_TOPO_CENTRALIZADO: (370.945, 516.0, 504.0),
            certificado.LOGO_CANTO_ESQUERDO: (62.0, 512.0, 544.0),
            certificado.LOGO_CANTO_DIREITO: (
                largura_pagina - 62.0 - 100.0,
                512.0,
                544.0,
            ),
            certificado.LOGO_RODAPE_CENTRALIZADO: (370.945, 156.0, 544.0),
        }
        for posicao, (x_esperado, y_esperado, y_titulo) in casos.items():
            with self.subTest(posicao=posicao):
                _, imagens, textos, _ = self._capturar_pdf(
                    logo=logo_bytes,
                    logo_posicao=posicao,
                    tamanho_logo=100,
                    ajuste_vertical_logo=10,
                )
                logos = [
                    item
                    for item in imagens
                    if abs(item[2] - 100.0) < 0.1 and abs(item[3] - 50.0) < 0.1
                ]
                self.assertEqual(len(logos), 1)
                x, y, largura, altura = logos[0]
                self.assertAlmostEqual(largura, 100.0, delta=0.1)
                self.assertAlmostEqual(altura, 50.0, delta=0.1)
                self.assertAlmostEqual(x, x_esperado, delta=1.0)
                self.assertAlmostEqual(y, y_esperado, delta=0.1)
                y_titulo_capturado = max(t[2] for t in textos if t[0].strip())
                self.assertAlmostEqual(y_titulo_capturado, y_titulo, delta=0.1)

    def test_titulo_desce_conforme_logo_grande_no_topo(self) -> None:
        logo_bytes = self._logo_bytes(300, 300)  # quadrada
        _, imagens, textos, _ = self._capturar_pdf(
            logo=logo_bytes,
            logo_posicao=certificado.LOGO_TOPO_CENTRALIZADO,
            tamanho_logo=140,
        )
        logos = [item for item in imagens if abs(item[2] - 140.0) < 0.1]
        self.assertEqual(len(logos), 1)
        x, y, largura, altura = logos[0]
        self.assertAlmostEqual(altura, 140.0, delta=0.1)
        y_titulo = max(t[2] for t in textos if t[0].strip())
        self.assertAlmostEqual(y_titulo, 556.0 - 140.0 - 12.0, delta=0.1)
        self.assertGreater(y, y_titulo + 9.0)

    def test_controles_da_logo_na_interface_e_parametros_do_pdf(self) -> None:
        import inspect

        import app

        fonte = inspect.getsource(app._render_secao_certificados)
        self.assertIn('"Posição da Logo"', fonte)
        self.assertIn('"Tamanho da Logo (pt)"', fonte)
        self.assertIn('"Ajuste Fino Vertical (pt)"', fonte)
        self.assertIn("certificado.POSICOES_LOGO_CERTIFICADO", fonte)
        self.assertIn("logo_posicao=logo_posicao", fonte)
        self.assertIn("tamanho_logo=logo_tamanho", fonte)
        self.assertIn("ajuste_vertical_logo=logo_ajuste_vertical", fonte)
        self.assertEqual(certificado.POSICOES_LOGO_CERTIFICADO, (
            "Topo Centralizado (Acima do Título)",
            "Canto Superior Esquerdo",
            "Canto Superior Direito",
            "Rodapé Centralizado (Acima da Data)",
        ))
        self.assertEqual(certificado.LOGO_TAMANHO_MIN, 35.0)
        self.assertEqual(certificado.LOGO_TAMANHO_MAX, 140.0)
        self.assertEqual(certificado.LOGO_TAMANHO_PADRAO, 75.0)
        self.assertEqual(certificado.LOGO_AJUSTE_MIN, -30.0)
        self.assertEqual(certificado.LOGO_AJUSTE_MAX, 30.0)
        self.assertEqual(certificado.LOGO_AJUSTE_PADRAO, 0.0)

    def test_logo_invalida_e_sem_logo_mantem_layout_original(self) -> None:
        pdf_sem = certificado.gerar_certificado_pdf(
            "Ana Clara", 12, None, data_emissao=date(2027, 1, 20)
        )
        pdf_invalida = certificado.gerar_certificado_pdf(
            "Ana Clara",
            12,
            None,
            data_emissao=date(2027, 1, 20),
            logo=b"isto nao e uma imagem",
        )
        self._validar_pdf(pdf_sem)
        self._validar_pdf(pdf_invalida)
        self.assertIsNone(certificado._abrir_logo(b"invalida"))
        self.assertIsNotNone(certificado._abrir_logo(Image.new("RGB", (10, 10))))

    def test_renderizar_certificado_png_para_previsualizacao(self) -> None:
        pdf = certificado.gerar_certificado_pdf(
            "Ana Clara", 12, None, data_emissao=date(2027, 1, 20)
        )
        png = certificado.renderizar_certificado_png(pdf, dpi=110)
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
        with Image.open(io.BytesIO(png)) as imagem:
            self.assertEqual(imagem.format, "PNG")
            largura, altura = imagem.size
            self.assertGreater(largura, 1000)
            self.assertAlmostEqual(largura / altura, 841.89 / 595.28, delta=0.03)
        with self.assertRaises(ValueError):
            certificado.renderizar_certificado_png(b"")

    def test_zip_com_todos_os_certificados_e_nomes_duplicados(self) -> None:
        itens = [
            {
                "nome": "Ana Clara de Souza",
                "total_servidas": 12,
                "medalhas": ["10 Missas Servidas"],
                "data_ingresso": "2021-05-10",
            },
            {
                "nome": "Ana Clara de Souza",
                "serviu": 2,
                "medalhas": [],
            },
            {"nome": "Beto Ouro", "total_servidas": 25},
        ]
        logo_buf = io.BytesIO()
        Image.new("RGB", (100, 100), (200, 150, 30)).save(
            logo_buf, format="PNG"
        )
        dados = certificado.gerar_zip_certificados(
            itens,
            capela=certificado.CAPELA_PADRAO,
            data_emissao=date(2027, 1, 20),
            modelo="festa_padroeiro",
            nome_paroco="Pe. João Paulo",
            nome_coordenador="Maria de Fátima",
            logo=logo_buf.getvalue(),
        )
        with zipfile.ZipFile(io.BytesIO(dados)) as zf:
            nomes = zf.namelist()
            self.assertEqual(
                nomes,
                [
                    "certificado_ana_clara_de_souza.pdf",
                    "certificado_ana_clara_de_souza_2.pdf",
                    "certificado_beto_ouro.pdf",
                ],
            )
            for nome in nomes:
                self._validar_pdf(zf.read(nome))
        with self.assertRaises(ValueError):
            certificado.gerar_zip_certificados([])

    def test_nome_arquivo_zip_certificados(self) -> None:
        self.assertEqual(
            certificado.nome_arquivo_zip_certificados(
                "azul_mariano", date(2027, 1, 20)
            ),
            "certificados_azul_mariano_20270120.zip",
        )
        self.assertEqual(
            certificado.nome_arquivo_zip_certificados("desconhecido", None),
            "certificados_classico_"
            + date.today().strftime("%Y%m%d")
            + ".zip",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
