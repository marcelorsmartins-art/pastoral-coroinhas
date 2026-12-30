# -*- coding: utf-8 -*-
"""Testes da ferramenta de recorte/enquadramento de foto (streamlit-cropper)."""

from __future__ import annotations

import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image

import app


class _UploadFake:
    def __init__(self, dados: bytes) -> None:
        self._dados = dados

    def getvalue(self) -> bytes:
        return self._dados


class TestRecorteFoto(unittest.TestCase):
    def test_ajustar_enquadramento_chama_cropper_e_devolve_400_png(self) -> None:
        original = Image.new("RGB", (900, 600), (120, 80, 200))
        recorte_fake = Image.new("RGB", (300, 300), (200, 120, 40))
        with (
            mock.patch.object(app, "st_cropper", return_value=recorte_fake) as cropper,
            mock.patch.object(app.st, "columns", return_value=[mock.MagicMock(), mock.MagicMock()]),
            mock.patch.object(app.st, "caption"),
            mock.patch.object(app.st, "markdown"),
            mock.patch.object(app.st, "image") as imagem,
            mock.patch.object(app.st, "info"),
        ):
            final = app.ajustar_enquadramento_foto(original, "teste_crop")
        kwargs = cropper.call_args.kwargs
        self.assertEqual(kwargs["aspect_ratio"], (1, 1))
        self.assertEqual(kwargs["box_color"], "#f59e0b")
        self.assertEqual(kwargs["return_type"], "image")
        self.assertTrue(kwargs["realtime_update"])
        self.assertTrue(kwargs["key"].startswith("teste_crop"))
        self.assertIsNotNone(final)
        self.assertEqual(final.size, (400, 400))
        self.assertEqual(final.mode, "RGB")
        imagem.assert_called()
        dados_previa = imagem.call_args.args[0]
        self.assertTrue(dados_previa.startswith(b"\x89PNG\r\n\x1a\n"))
        with Image.open(io.BytesIO(dados_previa)) as previa:
            self.assertEqual(previa.size, (400, 400))
            self.assertEqual(previa.format, "PNG")

    def test_imagem_pil_de_foto_corrige_transparencia_para_rgb(self) -> None:
        rgba = Image.new("RGBA", (40, 30), (0, 0, 0, 0))
        for x in range(20):
            for y in range(30):
                rgba.putpixel((x, y), (200, 10, 10, 255))
        normalizada = app._imagem_pil_de_foto(rgba)
        self.assertEqual(normalizada.mode, "RGB")
        self.assertEqual(normalizada.size, (40, 30))
        self.assertEqual(normalizada.getpixel((0, 0)), (200, 10, 10))
        self.assertEqual(normalizada.getpixel((39, 29)), (255, 255, 255))

        buffer = io.BytesIO()
        rgba.save(buffer, format="PNG")
        self.assertEqual(
            app._imagem_pil_de_foto(_UploadFake(buffer.getvalue())).mode, "RGB"
        )

    def test_salvar_foto_local_em_jpeg_quadrado(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            pasta = Path(temp) / "fotos"
            with (
                mock.patch.object(app.db, "usando_supabase", return_value=False),
                mock.patch.object(app, "PASTA_FOTOS", pasta),
            ):
                caminho = app._salvar_foto_coroinha(
                    Image.new("RGB", (400, 400), (10, 20, 30)), "Maria Clara"
                )
            self.assertTrue(Path(caminho).is_file())
            self.assertTrue(caminho.endswith(".jpg"))
            with Image.open(caminho) as salva:
                self.assertEqual(salva.format, "JPEG")
                self.assertEqual(salva.size, (app.TAMANHO_FOTO, app.TAMANHO_FOTO))

    def test_salvar_foto_envia_para_supabase(self) -> None:
        png = io.BytesIO()
        Image.new("RGB", (400, 400), (40, 50, 60)).save(png, format="PNG")
        with (
            mock.patch.object(app.db, "usando_supabase", return_value=True),
            mock.patch.object(
                app.db,
                "salvar_foto_cloud",
                return_value="https://exemplo/fotos/coroinha/teste.jpg",
            ) as salvar_cloud,
        ):
            caminho = app._salvar_foto_coroinha(_UploadFake(png.getvalue()), "João")
        self.assertEqual(caminho, "https://exemplo/fotos/coroinha/teste.jpg")
        dados = salvar_cloud.call_args.args[0]
        self.assertTrue(dados.startswith(b"\xff\xd8"))
        self.assertEqual(salvar_cloud.call_args.kwargs["mime"], "image/jpeg")
        self.assertEqual(salvar_cloud.call_args.kwargs["categoria"], "coroinha")
        self.assertEqual(salvar_cloud.call_args.kwargs["nome"], "João")

    def test_carregar_foto_para_recorte_le_arquivo_local(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            caminho = Path(temp) / "foto.png"
            Image.new("RGB", (80, 60), (1, 2, 3)).save(caminho, format="PNG")
            with mock.patch.object(app, "_foto_do_coroinha", return_value=(caminho.read_bytes(), "image/png")):
                imagem = app._carregar_foto_para_recorte(str(caminho), "Ana")
            self.assertIsNotNone(imagem)
            self.assertEqual(imagem.size, (80, 60))
        self.assertIsNone(app._carregar_foto_para_recorte(None, "Ana"))

    def test_salvar_logo_paroquia_em_config_com_png_e_transparencia(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            pasta_config = Path(temp) / "config"
            caminho = pasta_config / "logo_paroquia.png"
            rgba = Image.new("RGBA", (300, 150), (0, 0, 0, 0))
            for x in range(50, 250):
                for y in range(25, 125):
                    rgba.putpixel((x, y), (30, 90, 180, 255))
            buffer = io.BytesIO()
            rgba.save(buffer, format="PNG")
            with (
                mock.patch.object(app, "PASTA_CONFIG", pasta_config),
                mock.patch.object(app, "CAMINHO_LOGO_PAROQUIA", caminho),
            ):
                salvo = app._salvar_logo_paroquia(
                    _UploadFake(buffer.getvalue())
                )
            self.assertEqual(salvo, caminho)
            self.assertTrue(caminho.is_file())
            with Image.open(caminho) as logo:
                self.assertEqual(logo.format, "PNG")
                self.assertEqual(logo.mode, "RGBA")
                self.assertEqual(logo.size, (300, 150))
                self.assertEqual(logo.getpixel((5, 5))[3], 0)

    def test_salvar_logo_paroquia_rejeita_arquivo_invalido(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            pasta_config = Path(temp) / "config"
            caminho = pasta_config / "logo_paroquia.png"
            with (
                mock.patch.object(app, "PASTA_CONFIG", pasta_config),
                mock.patch.object(app, "CAMINHO_LOGO_PAROQUIA", caminho),
            ):
                with self.assertRaises(ValueError):
                    app._salvar_logo_paroquia(_UploadFake(b""))
                with self.assertRaises(ValueError):
                    app._salvar_logo_paroquia(_UploadFake(b"nao e imagem"))
            self.assertFalse(caminho.exists())


if __name__ == "__main__":
    unittest.main()
