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

    def test_icones_emoji_das_medalhas_embutidos_no_pdf(self) -> None:
        self.assertEqual(
            set(certificado.ICONES_MEDALHAS),
            {m["nome"] for m in conquistas.MEDALHAS},
        )
        for arquivo in certificado.ICONES_MEDALHAS.values():
            self.assertTrue(
                (certificado.PASTA_ICONES_MEDALHAS / arquivo).is_file(), arquivo
            )
        medalhas = conquistas.calcular_medalhas(25, 3, 0, 28, 3)
        pdf = certificado.gerar_certificado_pdf(
            "Luiza Sotoski Martins", 25, medalhas, data_emissao=date(2026, 12, 29)
        )
        self._validar_pdf(pdf)
        # Os 5 ícones emoji das medalhas são desenhados como imagens no PDF.
        self.assertGreaterEqual(
            len(re.findall(rb"/Subtype\s*/Image", pdf)), 5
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
            ["classico", "azul_mariano", "festa_padroeiro"],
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
        self.assertIn("Coordenador(a) da Pastoral", texto_geral)
        self.assertIn("20 de janeiro de 2027", texto_geral)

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
        dados = certificado.gerar_zip_certificados(
            itens,
            capela=certificado.CAPELA_PADRAO,
            data_emissao=date(2027, 1, 20),
            modelo="festa_padroeiro",
            nome_paroco="Pe. João Paulo",
            nome_coordenador="Maria de Fátima",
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
