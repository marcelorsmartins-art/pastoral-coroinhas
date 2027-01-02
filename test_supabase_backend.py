# -*- coding: utf-8 -*-
"""Testes do backend Supabase opcional (sem internet: PostgREST simulado).

Executar com: python -m unittest -v test_supabase_backend
"""

from __future__ import annotations

import copy
import io
import json
import os
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest import mock
from urllib import error as urlerror
from urllib import parse as urlparse

import database
import supabase_backend

SUPABASE_URL_TESTE = "https://projeto-teste.supabase.co"
SUPABASE_KEY_TESTE = "chave-anon-de-teste"


class _CabecalhosFake:
    def __init__(self, content_type: str) -> None:
        self._content_type = content_type

    def get_content_type(self) -> str:
        return self._content_type


class _RespostaFake:
    """Resposta mínima compatível com o uso de ``urlopen`` como context manager."""

    def __init__(
        self,
        payload=None,
        status: int = 200,
        *,
        dados: bytes | None = None,
        content_type: str = "application/json",
    ) -> None:
        self.status = status
        if dados is not None:
            self._dados = bytes(dados)
        elif payload is None:
            self._dados = b""
        else:
            self._dados = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.headers = _CabecalhosFake(content_type)

    def read(self) -> bytes:
        return self._dados

    def __enter__(self) -> "_RespostaFake":
        return self

    def __exit__(self, *args) -> bool:
        return False


class FakePostgrest:
    """Simula PostgREST + Storage do Supabase em memória (tabelas e bucket)."""

    def __init__(self) -> None:
        self.tabelas: dict[str, list[dict]] = {
            "coroinhas": [],
            "escalas": [],
            "participacoes": [],
            "caixa_pastoral": [],
            "reunioes": [],
            "presencas_reunioes": [],
            "quiz_tentativas": [],
            "guia_progresso": [],
            "portal_links": [],
            "caixa_historico": [],
            "campanhas": [],
            "estoque_vestes": [],
            "movimentacoes_vestes": [],
        }
        self._sequencias = {nome: 0 for nome in self.tabelas}
        # bucket -> {caminho: (bytes, mime)}
        self.storage: dict[str, dict[str, tuple[bytes, str]]] = {"fotos": {}}
        self.chamadas: list[tuple[str, str]] = []
        self.ultimos_headers: dict[str, str] = {}
        self.forcar_erro: tuple[int, str] | None = None
        # (metodo, endpoint, status, corpo); endpoint: tabela ou
        # "storage_upload" / "storage_list" / "storage_public".
        self.forcar_erro_em: tuple[str, str, int, str] | None = None

    def _erro(self, requisicao, status: int, corpo: str) -> urlerror.HTTPError:
        return urlerror.HTTPError(
            requisicao.full_url, status, "erro", {}, io.BytesIO(corpo.encode("utf-8"))
        )

    def _checar_erro(self, requisicao, metodo: str, endpoint: str) -> None:
        if self.forcar_erro is not None:
            status, corpo = self.forcar_erro
            raise self._erro(requisicao, status, corpo)
        if self.forcar_erro_em is not None:
            m, t, status, corpo = self.forcar_erro_em
            if (metodo, endpoint) == (m, t):
                raise self._erro(requisicao, status, corpo)

    def _checar_chave(self, requisicao, headers: dict[str, str]) -> None:
        if headers.get("apikey") != SUPABASE_KEY_TESTE or headers.get(
            "authorization"
        ) != f"Bearer {SUPABASE_KEY_TESTE}":
            raise self._erro(
                requisicao, 401, '{"code": "PGRST301", "message": "Invalid API key"}'
            )

    def urlopen(self, requisicao, timeout=None):
        metodo = requisicao.get_method()
        parsed = urlparse.urlparse(requisicao.full_url)
        headers = {str(k).lower(): str(v) for k, v in requisicao.header_items()}
        if parsed.path.startswith("/rest/v1/"):
            return self._postgrest(requisicao, metodo, parsed, headers)
        if parsed.path.startswith("/storage/v1/"):
            return self._storage(requisicao, metodo, parsed, headers)
        raise AssertionError(f"URL inesperada no fake: {requisicao.full_url}")

    def _postgrest(self, requisicao, metodo: str, parsed, headers: dict[str, str]):
        tabela = parsed.path.split("/rest/v1/", 1)[1].strip("/")
        self.ultimos_headers = headers
        self.chamadas.append((metodo, tabela))
        self._checar_erro(requisicao, metodo, tabela)
        self._checar_chave(requisicao, headers)
        if tabela not in self.tabelas:
            raise self._erro(
                requisicao,
                404,
                '{"code": "PGRST205", "message": "Could not find the table"}',
            )

        query = {
            k: v[-1]
            for k, v in urlparse.parse_qs(parsed.query, keep_blank_values=True).items()
        }
        prefer = headers.get("prefer", "")
        corpo = json.loads(requisicao.data.decode("utf-8")) if requisicao.data else None
        linhas = self.tabelas[tabela]

        if metodo == "GET":
            filtradas = self._filtrar(linhas, query)
            colunas = query.get("select", "*")
            resultado = []
            for linha in filtradas:
                if colunas and colunas != "*":
                    selecionadas = [c.strip() for c in colunas.split(",")]
                    resultado.append(
                        {c: copy.deepcopy(linha[c]) for c in selecionadas if c in linha}
                    )
                else:
                    resultado.append(copy.deepcopy(linha))
            if query.get("order"):
                coluna, _, direcao = query["order"].partition(".")
                resultado.sort(key=lambda l: l.get(coluna), reverse=(direcao == "desc"))
            if query.get("limit"):
                resultado = resultado[: int(query["limit"])]
            return _RespostaFake(resultado)

        if metodo == "POST":
            itens = corpo if isinstance(corpo, list) else [corpo]
            inseridos = []
            for item in itens:
                novo = dict(item)
                if "id" not in novo or novo["id"] is None:
                    self._sequencias[tabela] += 1
                    novo["id"] = self._sequencias[tabela]
                if tabela == "escalas" and "criado_em" not in novo:
                    novo["criado_em"] = "2026-12-28T21:00:00+00:00"
                linhas.append(novo)
                inseridos.append(copy.deepcopy(novo))
            if "return=representation" in prefer:
                return _RespostaFake(inseridos)
            return _RespostaFake(None, status=201)

        if metodo == "PATCH":
            afetadas = self._filtrar(linhas, query)
            for linha in afetadas:
                linha.update(corpo or {})
            if "return=representation" in prefer:
                return _RespostaFake(copy.deepcopy(afetadas))
            return _RespostaFake(None)

        if metodo == "DELETE":
            for linha in self._filtrar(linhas, query):
                linhas.remove(linha)
                if tabela == "reunioes":
                    restantes = self.tabelas.get("presencas_reunioes", [])
                    restantes[:] = [
                        p for p in restantes
                        if int(p.get("reuniao_id") or 0) != int(linha["id"])
                    ]
            return _RespostaFake(None)

        raise AssertionError(f"Método não suportado no fake: {metodo}")

    def _storage(self, requisicao, metodo: str, parsed, headers: dict[str, str]):
        resto = parsed.path[len("/storage/v1/"):]
        if resto.startswith("object/public/"):
            bucket, caminho = resto[len("object/public/"):].split("/", 1)
            caminho = urlparse.unquote(caminho)
            self.chamadas.append((metodo, f"storage_public:{bucket}/{caminho}"))
            self._checar_erro(requisicao, metodo, "storage_public")
            if bucket not in self.storage:
                raise self._erro(requisicao, 404, '{"error": "Bucket not found"}')
            item = self.storage[bucket].get(caminho)
            if item is None:
                raise self._erro(requisicao, 404, '{"error": "Object not found"}')
            dados, mime = item
            return _RespostaFake(dados=dados, content_type=mime)

        self.ultimos_headers = headers
        self._checar_chave(requisicao, headers)

        if resto.startswith("object/list/"):
            bucket = resto[len("object/list/"):].strip("/")
            self.chamadas.append((metodo, f"storage_list:{bucket}"))
            self._checar_erro(requisicao, metodo, "storage_list")
            corpo = json.loads(requisicao.data.decode("utf-8")) if requisicao.data else {}
            prefixo = str(corpo.get("prefix") or "").strip("/")
            if bucket not in self.storage:
                raise self._erro(requisicao, 404, '{"error": "Bucket not found"}')
            itens = []
            for caminho in sorted(self.storage[bucket]):
                if prefixo and not caminho.startswith(prefixo + "/"):
                    continue
                relativo = caminho[len(prefixo) + 1:] if prefixo else caminho
                if "/" in relativo:
                    continue
                _, mime = self.storage[bucket][caminho]
                itens.append(
                    {"name": relativo, "id": f"id-{caminho}", "metadata": {"mimetype": mime}}
                )
            return _RespostaFake(itens)

        if resto.startswith("object/"):
            bucket, caminho = resto[len("object/"):].split("/", 1)
            caminho = urlparse.unquote(caminho)
            self.chamadas.append((metodo, f"storage_upload:{bucket}/{caminho}"))
            self._checar_erro(requisicao, metodo, "storage_upload")
            if bucket not in self.storage:
                raise self._erro(
                    requisicao,
                    400,
                    '{"statusCode":"404","error":"Bucket not found",'
                    '"message":"Bucket not found","code":"NoSuchBucket"}',
                )
            existente = self.storage[bucket].get(caminho)
            if existente is not None and headers.get("x-upsert", "").lower() != "true":
                raise self._erro(
                    requisicao, 400,
                    '{"error":"Duplicate","message":"The resource already exists"}',
                )
            if metodo != "POST":
                raise AssertionError(f"Método de upload inesperado: {metodo}")
            self.storage[bucket][caminho] = (
                bytes(requisicao.data or b""),
                headers.get("content-type", "application/octet-stream"),
            )
            return _RespostaFake({"Key": f"{bucket}/{caminho}", "Id": f"id-{caminho}"})

        raise AssertionError(f"Caminho de Storage inesperado: {parsed.path}")

    @staticmethod
    def _filtrar(linhas: list[dict], query: dict[str, str]) -> list[dict]:
        filtros = {
            k: v for k, v in query.items() if k not in ("select", "order", "limit")
        }
        resultado = []
        for linha in linhas:
            ok = True
            for chave, valor in filtros.items():
                atual = linha.get(chave)
                if valor.startswith("eq."):
                    if str(atual) != valor[3:]:
                        ok = False
                        break
                elif valor.startswith("in.(") and valor.endswith(")"):
                    if str(atual) not in valor[4:-1].split(","):
                        ok = False
                        break
            if ok:
                resultado.append(linha)
        return resultado


class BaseSupabaseTest(unittest.TestCase):
    def setUp(self) -> None:
        self._env_anterior = {
            k: os.environ.get(k)
            for k in ("SUPABASE_URL", "SUPABASE_KEY", "PASTORAL_DB_PATH")
        }
        os.environ["SUPABASE_URL"] = SUPABASE_URL_TESTE
        os.environ["SUPABASE_KEY"] = SUPABASE_KEY_TESTE
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp.name) / "nao_usar.db"
        os.environ["PASTORAL_DB_PATH"] = str(self.db_path)
        self.fake = FakePostgrest()
        self._patch = mock.patch.object(
            supabase_backend.urlrequest, "urlopen", side_effect=self.fake.urlopen
        )
        self._patch.start()
        # Isola os testes de um eventual .streamlit/secrets.toml local.
        self._patch_segredo = mock.patch.object(
            database,
            "_ler_segredo",
            side_effect=lambda nome: (os.environ.get(nome) or "").strip() or None,
        )
        self._patch_segredo.start()
        database.init_db()

    def tearDown(self) -> None:
        self._patch_segredo.stop()
        self._patch.stop()
        for chave, valor in self._env_anterior.items():
            if valor is None:
                os.environ.pop(chave, None)
            else:
                os.environ[chave] = valor
        self._tmp.cleanup()

    def _cadastrar(self) -> dict[str, int]:
        return {
            "Ana": database.adicionar_coroinha(
                "Ana Clara", date(2012, 3, 10), "Pai da Ana", "Mãe da Ana", "(11) 99999-1111"
            ),
            "Bruno": database.adicionar_coroinha("Bruno Souza", "2011-07-22"),
            "Carla": database.adicionar_coroinha("Carla Dias"),
            "Diego": database.adicionar_coroinha("Diego Lima"),
        }


class TestModoSupabase(BaseSupabaseTest):
    def test_init_verifica_tabelas_e_nao_usa_sqlite(self) -> None:
        self.assertTrue(database.usando_supabase())
        self.assertEqual(database.backend_atual(), "supabase")
        self.assertIn("Supabase", database.descricao_backend())
        self.assertEqual(
            self.fake.chamadas[:6],
            [
                ("GET", "coroinhas"),
                ("GET", "escalas"),
                ("GET", "participacoes"),
                ("GET", "caixa_pastoral"),
                ("GET", "reunioes"),
                ("GET", "presencas_reunioes"),
            ],
        )
        self.assertEqual(self.fake.ultimos_headers["apikey"], SUPABASE_KEY_TESTE)
        self.assertEqual(
            self.fake.ultimos_headers["authorization"], f"Bearer {SUPABASE_KEY_TESTE}"
        )
        self.assertFalse(self.db_path.exists())


class TestCoroinhasSupabase(BaseSupabaseTest):
    def test_cadastrar_listar_ordenar_e_status(self) -> None:
        ids = self._cadastrar()
        self.assertEqual(ids, {"Ana": 1, "Bruno": 2, "Carla": 3, "Diego": 4})
        lista = database.listar_coroinhas()
        self.assertEqual(
            [c["nome"] for c in lista],
            ["Ana Clara", "Bruno Souza", "Carla Dias", "Diego Lima"],
        )
        self.assertEqual(
            set(lista[0].keys()),
            {
                "id", "nome", "data_nascimento", "data_ingresso", "nome_pai",
                "nome_mae", "telefone_pais", "foto_path", "ativo",
                "nivel_experiencia", "restricoes_dias", "indisponivel_ate",
                "pontos_quiz", "tamanho_tunica", "tamanho_sobrepeliz",
                "cargo",
            },
        )
        self.assertEqual(lista[0]["data_nascimento"], "2012-03-10")
        self.assertIsNone(lista[0]["data_ingresso"])
        self.assertEqual(lista[0]["nome_pai"], "Pai da Ana")
        self.assertEqual(lista[0]["telefone_pais"], "(11) 99999-1111")
        self.assertEqual(lista[0]["ativo"], 1)
        self.assertIsNone(lista[0]["foto_path"])
        self.assertEqual(lista[0]["nivel_experiencia"], "Intermediário")
        self.assertIsNone(lista[0]["restricoes_dias"])
        self.assertIsNone(lista[0]["indisponivel_ate"])
        self.assertEqual(lista[0]["pontos_quiz"], 0)
        self.assertEqual(lista[0]["tamanho_tunica"], "Não informada")
        self.assertEqual(lista[0]["cargo"], "Coroinha")

        database.adicionar_coroinha("zeca")
        database.adicionar_coroinha("Beatriz")
        self.assertEqual(
            [c["nome"] for c in database.listar_coroinhas()],
            ["Ana Clara", "Beatriz", "Bruno Souza", "Carla Dias", "Diego Lima", "zeca"],
        )

        self.assertTrue(database.atualizar_status_coroinha(ids["Carla"], False))
        self.assertFalse(database.atualizar_status_coroinha(9999, False))
        self.assertEqual(
            [c["nome"] for c in database.listar_coroinhas(somente_ativos=True)],
            ["Ana Clara", "Beatriz", "Bruno Souza", "Diego Lima", "zeca"],
        )
        carla = next(c for c in database.listar_coroinhas() if c["id"] == ids["Carla"])
        self.assertEqual(carla["ativo"], 0)
        self.assertTrue(database.atualizar_status_coroinha(ids["Carla"], True))
        self.assertEqual(len(database.listar_coroinhas(somente_ativos=True)), 6)
        with self.assertRaises(ValueError):
            database.adicionar_coroinha("   ")

    def test_atualizar_coroinha_parcial_e_limpar(self) -> None:
        ids = self._cadastrar()
        cid = ids["Ana"]

        self.assertTrue(database.atualizar_coroinha(cid, telefone_pais="(11) 98888-7777"))
        ana = next(c for c in database.listar_coroinhas() if c["id"] == cid)
        self.assertEqual(ana["telefone_pais"], "(11) 98888-7777")
        self.assertEqual(ana["nome"], "Ana Clara")
        self.assertEqual(ana["nome_pai"], "Pai da Ana")
        self.assertEqual(ana["data_nascimento"], "2012-03-10")

        self.assertTrue(
            database.atualizar_coroinha(
                cid,
                nome="Ana Clara Souza",
                data_nascimento=date(2013, 5, 1),
                nome_pai="",
                nome_mae=None,
                telefone_pais="(11) 91234-5678",
                foto_path=None,
            )
        )
        ana = next(c for c in database.listar_coroinhas() if c["id"] == cid)
        self.assertEqual(ana["nome"], "Ana Clara Souza")
        self.assertEqual(ana["data_nascimento"], "2013-05-01")
        self.assertIsNone(ana["nome_pai"])
        self.assertIsNone(ana["nome_mae"])
        self.assertEqual(ana["telefone_pais"], "(11) 91234-5678")
        self.assertIsNone(ana["foto_path"])

        self.assertFalse(database.atualizar_coroinha(9999, telefone_pais="(11) 90000-0000"))
        self.assertFalse(database.atualizar_coroinha(cid))
        with self.assertRaises(ValueError):
            database.atualizar_coroinha(cid, nome="   ")

    def test_novos_campos_experiencia_restricoes_e_indisponibilidade(self) -> None:
        cid = database.adicionar_coroinha(
            "Pedro Henrique",
            nivel_experiencia="experiente",
            restricoes_dias="Apenas Domingos",
            indisponivel_ate=date(2026, 12, 31),
        )
        pedro = next(c for c in database.listar_coroinhas() if c["id"] == cid)
        self.assertEqual(pedro["nivel_experiencia"], "Experiente")
        self.assertEqual(pedro["restricoes_dias"], "Apenas Domingos")
        self.assertEqual(pedro["indisponivel_ate"], "2026-12-31")

        self.assertTrue(
            database.atualizar_coroinha(
                cid,
                nivel_experiencia="Iniciante",
                restricoes_dias="Apenas Sábados",
                indisponivel_ate="2027-01-15",
            )
        )
        pedro = next(c for c in database.listar_coroinhas() if c["id"] == cid)
        self.assertEqual(pedro["nivel_experiencia"], "Iniciante")
        self.assertEqual(pedro["restricoes_dias"], "Apenas Sábados")
        self.assertEqual(pedro["indisponivel_ate"], "2027-01-15")

        self.assertTrue(
            database.atualizar_coroinha(
                cid,
                nivel_experiencia="",
                restricoes_dias="",
                indisponivel_ate=None,
            )
        )
        pedro = next(c for c in database.listar_coroinhas() if c["id"] == cid)
        self.assertEqual(pedro["nivel_experiencia"], "Intermediário")
        self.assertIsNone(pedro["restricoes_dias"])
        self.assertIsNone(pedro["indisponivel_ate"])

        with self.assertRaises(ValueError):
            database.adicionar_coroinha("Zeca", nivel_experiencia="Mestre")

        cid_coord = database.adicionar_coroinha("Maria", cargo="coordenadora")
        maria = next(c for c in database.listar_coroinhas() if c["id"] == cid_coord)
        self.assertEqual(maria["cargo"], "Coordenador(a)")
        self.assertTrue(database.eh_coordenador(maria))
        self.assertTrue(
            database.atualizar_coroinha(cid_coord, cargo="Coordenador(a) Geral")
        )
        maria = next(c for c in database.listar_coroinhas() if c["id"] == cid_coord)
        self.assertEqual(maria["cargo"], "Coordenador(a) Geral")
        self.assertTrue(database.eh_coordenador_geral(maria))
        self.assertTrue(database.atualizar_coroinha(cid_coord, cargo=""))
        maria = next(c for c in database.listar_coroinhas() if c["id"] == cid_coord)
        self.assertEqual(maria["cargo"], "Coroinha")
        with self.assertRaises(ValueError):
            database.atualizar_coroinha(cid, nivel_experiencia="Mestre")

        # Linha antiga sem as colunas novas assume o nível padrão.
        self.fake.tabelas["coroinhas"].append(
            {"id": 99, "nome": "Antigo", "ativo": 1}
        )
        antigo = next(c for c in database.listar_coroinhas() if c["id"] == 99)
        self.assertEqual(antigo["nivel_experiencia"], "Intermediário")
        self.assertIsNone(antigo["restricoes_dias"])
        self.assertIsNone(antigo["indisponivel_ate"])
        self.assertEqual(antigo["pontos_quiz"], 0)
        self.assertEqual(antigo["tamanho_tunica"], "Não informada")
        self.assertIsNone(antigo["data_ingresso"])

    def test_data_ingresso_adicionar_atualizar_e_limpar(self) -> None:
        cid = database.adicionar_coroinha(
            "Ana Clara", data_ingresso=date(2021, 5, 10)
        )
        ana = next(c for c in database.listar_coroinhas() if c["id"] == cid)
        self.assertEqual(ana["data_ingresso"], "2021-05-10")

        self.assertTrue(database.atualizar_coroinha(cid, data_ingresso="2022-03-15"))
        ana = next(c for c in database.listar_coroinhas() if c["id"] == cid)
        self.assertEqual(ana["data_ingresso"], "2022-03-15")

        self.assertTrue(database.atualizar_coroinha(cid, data_ingresso=None))
        ana = next(c for c in database.listar_coroinhas() if c["id"] == cid)
        self.assertIsNone(ana["data_ingresso"])

        with self.assertRaises(ValueError):
            database.adicionar_coroinha("Bia", data_ingresso="data errada")

    def test_tamanho_tunica_adicionar_e_atualizar(self) -> None:
        cid = database.adicionar_coroinha("Ana Clara", tamanho_tunica="g")
        ana = next(c for c in database.listar_coroinhas() if c["id"] == cid)
        self.assertEqual(ana["tamanho_tunica"], "G")

        self.assertTrue(database.atualizar_tamanho_tunica(cid, "propria"))
        ana = next(c for c in database.listar_coroinhas() if c["id"] == cid)
        self.assertEqual(ana["tamanho_tunica"], "Própria")

        self.assertTrue(database.atualizar_coroinha(cid, tamanho_tunica="PP"))
        ana = next(c for c in database.listar_coroinhas() if c["id"] == cid)
        self.assertEqual(ana["tamanho_tunica"], "PP")

        self.assertTrue(database.atualizar_tamanho_tunica(cid, ""))
        ana = next(c for c in database.listar_coroinhas() if c["id"] == cid)
        self.assertEqual(ana["tamanho_tunica"], "Não informada")

        self.assertFalse(database.atualizar_tamanho_tunica(9999, "M"))
        with self.assertRaises(ValueError):
            database.atualizar_tamanho_tunica(cid, "XG")
        with self.assertRaises(ValueError):
            database.adicionar_coroinha("Bruno", tamanho_tunica="Gigante")

    def test_pontos_quiz_somam_e_entram_no_ranking_como_bonus(self) -> None:
        ids = self._cadastrar()
        ana = ids["Ana"]
        self.assertEqual(database.adicionar_pontos_quiz(ana, 3), 3)
        self.assertEqual(database.adicionar_pontos_quiz(ana, 2), 5)
        self.assertEqual(database.adicionar_pontos_quiz(ana, 0), 5)
        lista = database.listar_coroinhas()
        self.assertEqual(
            next(c for c in lista if c["id"] == ana)["pontos_quiz"], 5
        )

        # Pontos do quiz não contam como missa servida.
        ranking = database.obter_ranking_performance()
        registro_ana = next(r for r in ranking if r["coroinha_id"] == ana)
        self.assertEqual(registro_ana["pontos_quiz"], 5)
        self.assertEqual(registro_ana["serviu"], 0)
        self.assertEqual(registro_ana["total_registros"], 0)

        with self.assertRaises(ValueError):
            database.adicionar_pontos_quiz(ana, -1)
        with self.assertRaises(ValueError):
            database.adicionar_pontos_quiz(ana, True)
        with self.assertRaises(ValueError):
            database.adicionar_pontos_quiz(9999, 2)


class TestCadastroMelhoriasSupabase(BaseSupabaseTest):
    def test_telefone_padronizado_e_validado(self) -> None:
        cid = database.adicionar_coroinha(
            "Ana Clara", telefone_pais="11988887777"
        )
        self.assertEqual(
            database.listar_coroinhas()[0]["telefone_pais"],
            "(11) 98888-7777",
        )
        self.assertTrue(
            database.atualizar_coroinha(cid, telefone_pais="(21) 3333-4444")
        )
        self.assertEqual(
            database.listar_coroinhas()[0]["telefone_pais"],
            "(21) 3333-4444",
        )
        with self.assertRaises(ValueError):
            database.adicionar_coroinha("Bruno", telefone_pais="123")
        with self.assertRaises(ValueError):
            database.atualizar_coroinha(cid, telefone_pais="123")

    def test_nome_duplicado_bloqueia_no_supabase(self) -> None:
        ana_id = database.adicionar_coroinha("Ana Clara")
        bruno_id = database.adicionar_coroinha("Bruno Souza")
        with self.assertRaises(ValueError):
            database.adicionar_coroinha("  ana   clara ")
        with self.assertRaises(ValueError):
            database.atualizar_coroinha(bruno_id, nome="Ána Clára")
        nomes = sorted(c["nome"] for c in database.listar_coroinhas())
        self.assertEqual(nomes, ["Ana Clara", "Bruno Souza"])
        self.assertTrue(database.atualizar_coroinha(ana_id, nome="Ana Clara"))

    def test_excluir_coroinha_sem_historico(self) -> None:
        cid = database.adicionar_coroinha("Sem Historico")
        self.assertTrue(database.excluir_coroinha(cid))
        self.assertEqual(database.listar_coroinhas(), [])
        self.assertFalse(database.excluir_coroinha(cid))

    def test_editar_cadastro_legado_sem_travar(self) -> None:
        cid = database.adicionar_coroinha(
            "Ana Clara", telefone_pais="(11) 99999-1111"
        )
        linha = next(
            l for l in self.fake.tabelas["coroinhas"] if int(l["id"]) == cid
        )
        linha["telefone_pais"] = "99999-8888"
        self.assertTrue(
            database.atualizar_coroinha(
                cid,
                nome="Ana Clara",
                telefone_pais="99999-8888",
                tamanho_tunica="M",
            )
        )
        atual = next(
            c for c in database.listar_coroinhas() if int(c["id"]) == cid
        )
        self.assertEqual(atual["telefone_pais"], "99999-8888")
        self.assertEqual(atual["tamanho_tunica"], "M")
        with self.assertRaises(ValueError):
            database.atualizar_coroinha(cid, telefone_pais="123")
        duplicado = dict(linha)
        duplicado["id"] = 99
        duplicado["nome"] = "ana clara"
        self.fake.tabelas["coroinhas"].append(duplicado)
        self.assertTrue(
            database.atualizar_coroinha(
                cid, nome="Ana Clara", cargo="Cerimoniário(a)"
            )
        )
        atual = next(
            c for c in database.listar_coroinhas() if int(c["id"]) == cid
        )
        self.assertEqual(atual["cargo"], "Cerimoniário(a)")

    def test_excluir_coroinha_com_historico_bloqueia(self) -> None:
        cid = database.adicionar_coroinha("Com Escala")
        database.salvar_escala("2026-01-04", funcoes={"Cruz": cid})
        with self.assertRaises(ValueError):
            database.excluir_coroinha(cid)
        self.assertEqual(
            [c["id"] for c in database.listar_coroinhas()], [cid]
        )

        cid_reuniao = database.adicionar_coroinha("Com Reuniao")
        database.salvar_reuniao(
            "2026-02-01", "Ensaio", presentes=[cid_reuniao]
        )
        with self.assertRaises(ValueError):
            database.excluir_coroinha(cid_reuniao)
        self.assertIn(
            cid_reuniao, [c["id"] for c in database.listar_coroinhas()]
        )


class TestCaixaSupabase(BaseSupabaseTest):
    def test_movimentos_caixa_crud_e_resumo(self) -> None:
        mid1 = database.adicionar_movimento_caixa(
            "2026-02-01", "Entrada", "Rifa", 150.50, "Maria"
        )
        mid2 = database.adicionar_movimento_caixa(
            date(2026, 2, 3), "saida", "Compra de cordões", "25,75", None
        )
        mid3 = database.adicionar_movimento_caixa(
            "2026-02-03", "Saída", "Lanche", 10, "João"
        )
        self.assertEqual((mid1, mid2, mid3), (1, 2, 3))

        movimentos = database.listar_movimentos_caixa()
        self.assertEqual([m["id"] for m in movimentos], [3, 2, 1])
        self.assertEqual(
            [m["data_movimento"] for m in movimentos],
            ["2026-02-03", "2026-02-03", "2026-02-01"],
        )
        self.assertEqual(movimentos[1]["tipo"], "Saída")
        self.assertEqual(movimentos[1]["descricao"], "Compra de cordões")
        self.assertEqual(movimentos[1]["valor"], 25.75)
        self.assertIsNone(movimentos[1]["responsavel"])
        self.assertEqual(movimentos[2]["responsavel"], "Maria")

        self.assertEqual(
            database.resumo_caixa(),
            {
                "total_entradas": 150.5,
                "total_saidas": 35.75,
                "saldo": 114.75,
            },
        )

        self.assertTrue(database.excluir_movimento_caixa(mid2))
        self.assertFalse(database.excluir_movimento_caixa(mid2))
        self.assertFalse(database.excluir_movimento_caixa(9999))
        self.assertEqual(
            [m["id"] for m in database.listar_movimentos_caixa()], [3, 1]
        )
        self.assertEqual(
            database.resumo_caixa()["saldo"], 140.5
        )

        with self.assertRaises(ValueError):
            database.adicionar_movimento_caixa("2026-02-01", "Doação", "X", 10)
        with self.assertRaises(ValueError):
            database.adicionar_movimento_caixa("2026-02-01", "Entrada", "  ", 10)
        with self.assertRaises(ValueError):
            database.adicionar_movimento_caixa("2026-02-01", "Entrada", "X", 0)
        with self.assertRaises(ValueError):
            database.adicionar_movimento_caixa("2026-02-01", "Entrada", "X", -5)
        with self.assertRaises(ValueError):
            database.adicionar_movimento_caixa("31/12/2026", "Entrada", "X", 5)
        with self.assertRaises(ValueError):
            database.adicionar_movimento_caixa("", "Entrada", "X", 5)
        self.assertEqual(len(self.fake.tabelas["caixa_pastoral"]), 2)


class TestReunioesSupabase(BaseSupabaseTest):
    def test_reunioes_presencas_excluir_e_medalha(self) -> None:
        ids = self._cadastrar()
        r1 = database.salvar_reuniao(
            "2026-03-01", "Formação Mensal", "Tema: liturgia",
            [ids["Ana"], ids["Bruno"], ids["Ana"]],
        )
        r2 = database.salvar_reuniao(
            date(2026, 3, 8), "Ensaio Festa de São Sebastião", None, [ids["Ana"]]
        )
        r3 = database.salvar_reuniao("2026-03-15", "Formação Mensal", "", [])
        self.assertEqual((r1, r2, r3), (1, 2, 3))

        reunioes = database.listar_reunioes()
        self.assertEqual([r["id"] for r in reunioes], [3, 2, 1])
        self.assertEqual(reunioes[2]["data_reuniao"], "2026-03-01")
        self.assertEqual(reunioes[2]["tema"], "Formação Mensal")
        self.assertEqual(reunioes[2]["observacoes"], "Tema: liturgia")
        self.assertEqual(reunioes[2]["total_presentes"], 2)
        self.assertEqual(reunioes[1]["total_presentes"], 1)
        self.assertIsNone(reunioes[1]["observacoes"])
        self.assertEqual(reunioes[0]["total_presentes"], 0)

        presencas = database.listar_presencas_reunioes()
        self.assertEqual(
            [(p["reuniao_id"], p["nome"], p["presente"]) for p in presencas],
            [
                (1, "Ana Clara", 1),
                (1, "Bruno Souza", 1),
                (2, "Ana Clara", 1),
            ],
        )

        # Presença com presente=0 não conta como comparecimento.
        self.fake.tabelas["presencas_reunioes"].append(
            {
                "id": 99,
                "reuniao_id": r1,
                "coroinha_id": ids["Carla"],
                "presente": 0,
            }
        )
        ranking = {r["nome"]: r for r in database.obter_ranking_performance()}
        self.assertEqual(ranking["Ana Clara"]["reunioes_presentes"], 2)
        self.assertEqual(ranking["Carla Dias"]["reunioes_presentes"], 0)

        # Terceira reunião da Ana libera a medalha Coroinha Aplicado.
        database.salvar_reuniao("2026-03-22", "Ensaio", None, [ids["Ana"]])
        ranking = {r["nome"]: r for r in database.obter_ranking_performance()}
        self.assertEqual(ranking["Ana Clara"]["reunioes_presentes"], 3)
        self.assertIn(
            "Coroinha Aplicado",
            [m["nome"] for m in ranking["Ana Clara"]["medalhas"]],
        )
        self.assertNotIn(
            "Coroinha Aplicado",
            [m["nome"] for m in ranking["Bruno Souza"]["medalhas"]],
        )

        self.assertTrue(database.excluir_reuniao(r1))
        self.assertFalse(database.excluir_reuniao(r1))
        self.assertFalse(database.excluir_reuniao(9999))
        self.assertEqual(
            [r["id"] for r in database.listar_reunioes()], [4, 3, 2]
        )
        self.assertEqual(
            [p["reuniao_id"] for p in database.listar_presencas_reunioes()],
            [2, 4],
        )

        total_reunioes = len(self.fake.tabelas["reunioes"])
        with self.assertRaises(ValueError):
            database.salvar_reuniao("", "Formação")
        with self.assertRaises(ValueError):
            database.salvar_reuniao("2026-03-01", "   ")
        with self.assertRaises(ValueError):
            database.salvar_reuniao("2026-03-01", "Formação", None, [9999])
        with self.assertRaises(ValueError):
            database.salvar_reuniao("2026-03-01", "Formação", None, "abc")
        with self.assertRaises(ValueError):
            database.excluir_reuniao("abc")
        self.assertEqual(len(self.fake.tabelas["reunioes"]), total_reunioes)

    def test_atualizar_reuniao_e_presencas(self) -> None:
        ids = self._cadastrar()
        rid = database.salvar_reuniao(
            "2026-03-01", "Formação Mensal", "Tema: liturgia", [ids["Ana"]]
        )
        # Falha ao acrescentar presença nova não pode apagar as antigas nem
        # alterar os dados da reunião.
        self.fake.forcar_erro_em = (
            "POST", "presencas_reunioes", 500, '{"message": "falha simulada"}',
        )
        with self.assertRaises(database.ErroBanco):
            database.atualizar_reuniao(
                rid, date(2026, 3, 2), "Falha", "x", [ids["Bruno"], ids["Carla"]]
            )
        self.fake.forcar_erro_em = None
        self.assertEqual(
            [(p["nome"], p["presente"]) for p in database.listar_presencas_reunioes()],
            [("Ana Clara", 1)],
        )
        self.assertEqual(database.listar_reunioes()[0]["data_reuniao"], "2026-03-01")
        self.assertEqual(database.listar_reunioes()[0]["tema"], "Formação Mensal")

        self.assertTrue(
            database.atualizar_reuniao(
                rid,
                date(2026, 3, 2),
                "Formação Mensal (atualizada)",
                "Novo tema",
                [ids["Bruno"], ids["Carla"]],
            )
        )
        reunioes = database.listar_reunioes()
        self.assertEqual(len(reunioes), 1)
        self.assertEqual(reunioes[0]["data_reuniao"], "2026-03-02")
        self.assertEqual(reunioes[0]["tema"], "Formação Mensal (atualizada)")
        self.assertEqual(reunioes[0]["observacoes"], "Novo tema")
        self.assertEqual(reunioes[0]["total_presentes"], 2)
        self.assertEqual(
            [(p["nome"], p["presente"]) for p in database.listar_presencas_reunioes()],
            [("Bruno Souza", 1), ("Carla Dias", 1)],
        )

        self.assertTrue(
            database.atualizar_reuniao(rid, "2026-03-03", "Ensaio", "", [])
        )
        self.assertEqual(database.listar_presencas_reunioes(), [])
        self.assertEqual(database.listar_reunioes()[0]["total_presentes"], 0)

        self.assertFalse(
            database.atualizar_reuniao(9999, "2026-03-04", "Ensaio", None, [])
        )
        with self.assertRaises(ValueError):
            database.atualizar_reuniao(rid, "31/03/2026", "Ensaio", None, [])
        with self.assertRaises(ValueError):
            database.atualizar_reuniao(rid, "2026-03-04", "   ", None, [])
        with self.assertRaises(ValueError):
            database.atualizar_reuniao(rid, "2026-03-04", "Ensaio", None, [9999])
        with self.assertRaises(ValueError):
            database.atualizar_reuniao(rid, "2026-03-04", "Ensaio", None, "abc")
        self.assertEqual(database.listar_reunioes()[0]["data_reuniao"], "2026-03-03")

    def test_falha_ao_salvar_presencas_remove_reuniao(self) -> None:
        ids = self._cadastrar()
        self.fake.forcar_erro_em = (
            "POST", "presencas_reunioes", 500, '{"message": "falha simulada"}',
        )
        with self.assertRaises(database.ErroBanco):
            database.salvar_reuniao(
                "2026-03-01", "Formação Mensal", None, [ids["Ana"]]
            )
        self.assertEqual(self.fake.tabelas["reunioes"], [])
        self.assertEqual(self.fake.tabelas["presencas_reunioes"], [])


class TestEscalasSupabase(BaseSupabaseTest):
    def _cenario(self) -> tuple[dict[str, int], int]:
        ids = self._cadastrar()
        escala_id = database.salvar_escala(
            date(2026, 1, 18),
            capela="Capela São Sebastião",
            responsaveis=["Maria", "João"],
            funcoes={
                "Procissão": ["Ana Clara", "Bruno Souza"],
                "Cruz": ids["Carla"],
                "Credência": [ids["Diego"], ids["Ana"]],
                "Ofertório": None,
                "Missal": "  ",
            },
        )
        return ids, escala_id

    def test_salvar_listar_e_participacoes(self) -> None:
        _ids, eid = self._cenario()
        self.assertEqual(eid, 1)
        self.assertEqual(len(self.fake.tabelas["participacoes"]), 5)

        escalas = database.listar_escalas()
        self.assertEqual(len(escalas), 1)
        escala = escalas[0]
        self.assertEqual(escala["data_missa"], "2026-01-18")
        self.assertEqual(escala["dia_semana"], "Domingo")
        self.assertEqual(escala["capela"], "Capela São Sebastião")
        self.assertEqual(escala["responsaveis"], "Maria, João")
        self.assertEqual(escala["total_participacoes"], 5)
        self.assertIsInstance(escala["funcoes_json"], str)
        self.assertEqual(
            escala["funcoes"],
            {
                "Procissão": ["Ana Clara", "Bruno Souza"],
                "Cruz": "Carla Dias",
                "Credência": ["Diego Lima", "Ana Clara"],
            },
        )

        parts = database.obter_participacoes_escala(eid)
        self.assertEqual(
            [(p["nome"], p["funcao"], p["status"]) for p in parts],
            [
                ("Ana Clara", "Procissão", "Presente"),
                ("Bruno Souza", "Procissão", "Presente"),
                ("Carla Dias", "Cruz", "Presente"),
                ("Diego Lima", "Credência", "Presente"),
                ("Ana Clara", "Credência", "Presente"),
            ],
        )
        self.assertEqual(
            set(parts[0].keys()),
            {
                "id", "escala_id", "coroinha_id", "nome", "foto_path",
                "funcao", "status", "substituto_de_id", "substituto_de_nome",
            },
        )
        self.assertIsNone(parts[0]["substituto_de_id"])
        self.assertIsNone(parts[0]["substituto_de_nome"])
        self.assertEqual(escala["chamada_realizada"], 0)
        self.assertEqual(escala["total_presentes"], 5)
        self.assertEqual(escala["total_faltas"], 0)
        self.assertEqual(escala["total_substituicoes"], 0)
        self.assertEqual(database.obter_participacoes_escala(999), [])

        eid2 = database.salvar_escala(
            "2026-02-01", capela="Matriz", funcoes_json='{"Cruz": "Carla Dias"}'
        )
        self.assertEqual(eid2, 2)
        e2 = next(x for x in database.listar_escalas() if x["id"] == eid2)
        self.assertEqual(e2["dia_semana"], "Domingo")
        self.assertEqual(e2["funcoes"], {"Cruz": "Carla Dias"})
        self.assertEqual(e2["total_participacoes"], 1)

        self.assertEqual([x["id"] for x in database.listar_escalas()], [2, 1])
        self.assertEqual(
            [x["id"] for x in database.listar_escalas(capela="matriz")], [2]
        )
        self.assertEqual(
            [
                x["id"]
                for x in database.listar_escalas(
                    data_inicio="2026-01-01", data_fim="2026-01-31"
                )
            ],
            [1],
        )

        todas = database.listar_participacoes()
        self.assertEqual(len(todas), 6)
        self.assertEqual(
            [(p["data_missa"], p["nome"], p["funcao"], p["status"]) for p in todas],
            [
                ("2026-01-18", "Ana Clara", "Procissão", "Presente"),
                ("2026-01-18", "Bruno Souza", "Procissão", "Presente"),
                ("2026-01-18", "Carla Dias", "Cruz", "Presente"),
                ("2026-01-18", "Diego Lima", "Credência", "Presente"),
                ("2026-01-18", "Ana Clara", "Credência", "Presente"),
                ("2026-02-01", "Carla Dias", "Cruz", "Presente"),
            ],
        )
        self.assertEqual(todas[0]["capela"], "Capela São Sebastião")
        self.assertEqual(todas[-1]["capela"], "Matriz")

    def test_presenca_substituicao_e_ranking(self) -> None:
        ids, eid = self._cenario()
        parts = database.obter_participacoes_escala(eid)
        p_ana, p_bruno, p_carla, p_diego = parts[0], parts[1], parts[2], parts[3]
        eduardo_id = database.adicionar_coroinha("Eduardo Ramos")

        self.assertTrue(database.atualizar_presenca(p_ana["id"], "faltou"))
        self.assertEqual(database.obter_participacoes_escala(eid)[0]["status"], "Faltou")
        self.assertTrue(database.atualizar_presenca(p_diego["id"], "Presente"))
        self.assertFalse(database.atualizar_presenca(9999, "Faltou"))
        with self.assertRaises(ValueError):
            database.atualizar_presenca(p_ana["id"], "Talvez")
        escala_apos_presenca = database.listar_escalas()[0]
        self.assertEqual(escala_apos_presenca["chamada_realizada"], 1)
        self.assertEqual(escala_apos_presenca["total_faltas"], 1)

        # Bruno foi substituído por Eduardo (que não estava escalado)
        self.assertTrue(
            database.registrar_substituicao(p_bruno["id"], eduardo_id)
        )
        parts2 = database.obter_participacoes_escala(eid)
        self.assertEqual(parts2[1]["nome"], "Eduardo Ramos")
        self.assertEqual(parts2[1]["status"], "Substituido")
        self.assertEqual(parts2[1]["substituto_de_id"], ids["Bruno"])
        self.assertEqual(parts2[1]["substituto_de_nome"], "Bruno Souza")
        funcoes = database.listar_escalas()[0]["funcoes"]
        self.assertEqual(funcoes["Procissão"], ["Ana Clara", "Eduardo Ramos"])
        self.assertEqual(funcoes["Credência"], ["Diego Lima", "Ana Clara"])

        # Vaga substituída não aceita troca direta de presença: precisa desfazer.
        with self.assertRaises(ValueError):
            database.atualizar_presenca(p_bruno["id"], "Presente")
        with self.assertRaises(ValueError):
            database.atualizar_presenca(p_bruno["id"], "Faltou")
        self.assertEqual(
            database.obter_participacoes_escala(eid)[1]["status"], "Substituido"
        )

        # Não permite substituir por alguém já escalado na mesma missa.
        with self.assertRaises(ValueError):
            database.registrar_substituicao(p_carla["id"], ids["Diego"])
        with self.assertRaises(ValueError):
            database.registrar_substituicao(p_carla["id"], ids["Carla"])
        with self.assertRaises(ValueError):
            database.registrar_substituicao(p_carla["id"], 9999)
        with self.assertRaises(ValueError):
            database.registrar_substituicao(p_bruno["id"], ids["Ana"])
        self.assertFalse(database.registrar_substituicao(9999, ids["Carla"]))

        ranking = database.obter_ranking_performance()
        # Ana, Diego e Eduardo estavam em duas funções/missas; cada um conta
        # aquela missa uma única vez. Ana faltou em Procissão mas serviu em
        # Credência, então prevalece Presente.
        self.assertEqual(
            [
                (
                    r["nome"], r["serviu"], r["faltas"], r["substituicoes"],
                    r["presentes"], r["taxa_presenca"], r["total_registros"],
                )
                for r in ranking
            ],
            [
                ("Ana Clara", 1, 0, 0, 1, 100.0, 1),
                ("Carla Dias", 1, 0, 0, 1, 100.0, 1),
                ("Diego Lima", 1, 0, 0, 1, 100.0, 1),
                ("Eduardo Ramos", 1, 0, 1, 0, 100.0, 1),
                ("Bruno Souza", 0, 0, 0, 0, 0.0, 0),
            ],
        )
        self.assertEqual(ranking[0]["coroinha_id"], ids["Ana"])
        self.assertEqual(ranking[0]["ativo"], 1)
        self.assertEqual(ranking[0]["medalhas"], [])
        self.assertEqual(ranking[1]["medalhas"], [])

        # Desfazer a substituição devolve a vaga ao Bruno e restaura a função.
        self.assertTrue(database.desfazer_substituicao(p_bruno["id"]))
        parts3 = database.obter_participacoes_escala(eid)
        self.assertEqual(parts3[1]["nome"], "Bruno Souza")
        self.assertEqual(parts3[1]["status"], "Presente")
        self.assertIsNone(parts3[1]["substituto_de_id"])
        self.assertIsNone(parts3[1]["substituto_de_nome"])
        funcoes3 = database.listar_escalas()[0]["funcoes"]
        self.assertEqual(funcoes3["Procissão"], ["Ana Clara", "Bruno Souza"])
        self.assertFalse(database.desfazer_substituicao(9999))
        with self.assertRaises(ValueError):
            database.desfazer_substituicao(p_bruno["id"])

        database.atualizar_status_coroinha(ids["Carla"], False)
        self.assertEqual(
            [r["nome"] for r in database.obter_ranking_performance(somente_ativos=True)],
            ["Ana Clara", "Bruno Souza", "Diego Lima", "Eduardo Ramos"],
        )

    def test_marcar_todos_limpar_e_fallback_coluna_chamada(self) -> None:
        _ids, eid = self._cenario()
        escala = database.listar_escalas()[0]
        self.assertEqual(escala["chamada_realizada"], 0)
        self.assertEqual(escala["total_presentes"], 5)
        self.assertEqual(escala["total_faltas"], 0)
        self.assertEqual(escala["total_substituicoes"], 0)

        parts = database.obter_participacoes_escala(eid)
        self.assertTrue(database.atualizar_presenca(parts[0]["id"], "Faltou"))
        self.assertEqual(database.listar_escalas()[0]["chamada_realizada"], 1)
        self.assertEqual(database.listar_escalas()[0]["total_faltas"], 1)

        # Sem a coluna chamada_realizada (projeto ainda sem a migração v8), a
        # marcação automática não quebra o salvamento da presença.
        self.fake.forcar_erro_em = (
            "PATCH",
            "escalas",
            400,
            '{"code":"PGRST204","message":"Could not find the '
            '\'chamada_realizada\' column of \'escalas\'"}',
        )
        self.assertTrue(database.atualizar_presenca(parts[1]["id"], "Faltou"))
        self.assertEqual(
            database.obter_participacoes_escala(eid)[1]["status"], "Faltou"
        )
        # A ação explícita propaga o erro com orientação da migração v8.
        with self.assertRaises(database.ErroBanco) as ctx:
            database.definir_chamada_realizada(eid, True)
        self.assertIn("supabase_migration_v8.sql", str(ctx.exception))
        self.fake.forcar_erro_em = None

        self.assertTrue(database.marcar_todos_presentes(eid))
        self.assertEqual(
            [p["status"] for p in database.obter_participacoes_escala(eid)],
            ["Presente"] * 5,
        )
        self.assertEqual(database.listar_escalas()[0]["chamada_realizada"], 1)

        self.assertTrue(database.definir_chamada_realizada(eid, False))
        self.assertEqual(database.listar_escalas()[0]["chamada_realizada"], 0)
        self.assertTrue(database.definir_chamada_realizada(eid, True))

        # Limpar a chamada zera status e a flag; substituição é desfeita.
        eduardo_id = database.adicionar_coroinha("Eduardo Ramos")
        parts = database.obter_participacoes_escala(eid)
        self.assertTrue(
            database.registrar_substituicao(parts[1]["id"], eduardo_id)
        )
        self.assertTrue(database.limpar_chamada(eid))
        parts = database.obter_participacoes_escala(eid)
        self.assertEqual(parts[1]["nome"], "Bruno Souza")
        self.assertEqual(parts[1]["status"], "Presente")
        self.assertTrue(all(p["status"] == "Presente" for p in parts))
        self.assertEqual(database.listar_escalas()[0]["chamada_realizada"], 0)
        self.assertEqual(
            database.listar_escalas()[0]["funcoes"]["Procissão"],
            ["Ana Clara", "Bruno Souza"],
        )

        self.assertFalse(database.marcar_todos_presentes(9999))
        self.assertFalse(database.limpar_chamada(9999))
        self.assertFalse(database.definir_chamada_realizada(9999, True))

    def test_ranking_calcula_medalhas_no_supabase(self) -> None:
        ids = self._cadastrar()
        # Dez missas diferentes com Ana em uma função em cada uma.
        for dia in range(1, 11):
            database.salvar_escala(
                f"2026-01-{dia:02d}",
                funcoes={"Cruciferário": "Ana Clara"},
            )

        ranking = database.obter_ranking_performance()
        ana = next(r for r in ranking if r["coroinha_id"] == ids["Ana"])
        nomes_ana = [m["nome"] for m in ana["medalhas"]]
        self.assertEqual(nomes_ana, ["10 Missas Servidas", "100% Assíduo"])
        self.assertEqual(ana["serviu"], 10)
        self.assertEqual(ana["total_registros"], 10)

        bruno = next(r for r in ranking if r["coroinha_id"] == ids["Bruno"])
        self.assertEqual(bruno["medalhas"], [])

    def test_ranking_conta_uma_missa_por_escala_com_varias_funcoes(self) -> None:
        ids = self._cadastrar()
        database.salvar_escala(
            "2026-01-18",
            funcoes={
                "Procissão": "Ana Clara",
                "Leitura 1": "Ana Clara",
                "Credência": "Ana Clara",
            },
        )
        e_parcial = database.salvar_escala(
            "2026-01-25",
            funcoes={"Procissão": "Ana Clara", "Credência": "Ana Clara"},
        )
        parts = database.obter_participacoes_escala(e_parcial)
        database.atualizar_presenca(parts[0]["id"], "Faltou")
        database.atualizar_presenca(parts[1]["id"], "Presente")

        ranking = database.obter_ranking_performance()
        ana = next(r for r in ranking if r["coroinha_id"] == ids["Ana"])
        self.assertEqual(ana["presentes"], 2)
        self.assertEqual(ana["substituicoes"], 0)
        self.assertEqual(ana["faltas"], 0)
        self.assertEqual(ana["serviu"], 2)
        self.assertEqual(ana["total_registros"], 2)
        self.assertEqual(ana["taxa_presenca"], 100.0)

    def test_ranking_filtra_por_periodo_e_inclui_proxima_medalha(self) -> None:
        ids = self._cadastrar()
        database.salvar_escala("2026-01-10", funcoes={"Cruciferário": "Ana Clara"})
        database.salvar_escala("2026-02-10", funcoes={"Cruciferário": "Ana Clara"})
        database.salvar_escala("2026-03-10", funcoes={"Cruciferário": "Bruno Souza"})

        jan = {
            r["coroinha_id"]: r
            for r in database.obter_ranking_performance(
                data_inicio="2026-01-01", data_fim="2026-01-31"
            )
        }
        self.assertEqual(jan[ids["Ana"]]["serviu"], 1)
        self.assertEqual(jan[ids["Bruno"]]["serviu"], 0)
        # Medalhas e próxima medalha usam o histórico completo (Ana tem 2
        # missas somando janeiro e fevereiro), não o recorte do período.
        self.assertEqual(jan[ids["Ana"]]["proxima_medalha"]["id"], "cem_por_cento")
        self.assertEqual(jan[ids["Ana"]]["proxima_medalha"]["atual"], 2)
        self.assertEqual(jan[ids["Ana"]]["proxima_medalha"]["restante"], 1)

        todos = {
            r["coroinha_id"]: r for r in database.obter_ranking_performance()
        }
        self.assertEqual(todos[ids["Ana"]]["serviu"], 2)
        self.assertEqual(todos[ids["Bruno"]]["serviu"], 1)
        self.assertEqual(todos[ids["Ana"]]["proxima_medalha"]["id"], "cem_por_cento")
        self.assertEqual(todos[ids["Ana"]]["proxima_medalha"]["restante"], 1)

        sem_dados = database.obter_ranking_performance(data_inicio="2027-01-01")
        self.assertTrue(all(r["serviu"] == 0 for r in sem_dados))


class TestErrosERollbackSupabase(BaseSupabaseTest):
    def test_salvar_escala_com_coroinha_inexistente(self) -> None:
        self._cadastrar()
        with self.assertRaises(ValueError) as ctx:
            database.salvar_escala("2026-01-18", funcoes={"Cruz": "Fulano"})
        self.assertIn("não encontrado", str(ctx.exception))
        with self.assertRaises(ValueError):
            database.salvar_escala("", funcoes={"Cruz": "Ana Clara"})
        with self.assertRaises(ValueError):
            database.salvar_escala("2026-01-18", funcoes={"Cruz": 999})
        self.assertEqual(self.fake.tabelas["escalas"], [])
        self.assertEqual(self.fake.tabelas["participacoes"], [])

    def test_falha_ao_salvar_participacoes_remove_escala(self) -> None:
        self._cadastrar()
        self.fake.forcar_erro_em = (
            "POST", "participacoes", 500, '{"message": "falha simulada"}',
        )
        with self.assertRaises(database.ErroBanco):
            database.salvar_escala("2026-01-18", funcoes={"Cruz": "Carla Dias"})
        self.assertEqual(self.fake.tabelas["escalas"], [])
        self.assertEqual(self.fake.tabelas["participacoes"], [])

    def test_mensagens_de_erro_http(self) -> None:
        self.fake.forcar_erro = (401, '{"message": "Invalid API key"}')
        with self.assertRaises(database.ErroBanco) as ctx:
            database.listar_coroinhas()
        self.assertIn("recusou a chave", str(ctx.exception))
        self.assertIn("Invalid API key", str(ctx.exception))

        self.fake.forcar_erro = (
            404, '{"code": "PGRST205", "message": "Could not find the table"}',
        )
        with self.assertRaises(database.ErroBanco) as ctx:
            database.listar_escalas()
        self.assertIn("supabase_schema.sql", str(ctx.exception))
        self.assertIn("supabase_migration_v4.sql", str(ctx.exception))
        self.assertIn("supabase_migration_v5.sql", str(ctx.exception))

        self.fake.forcar_erro = (
            400,
            '{"code": "42703", "message": "column coroinhas.nivel_experiencia does not exist"}',
        )
        with self.assertRaises(database.ErroBanco) as ctx:
            database.listar_coroinhas()
        self.assertIn("supabase_migration_v2.sql", str(ctx.exception))
        self.assertIn("supabase_migration_v3.sql", str(ctx.exception))
        self.assertIn("supabase_migration_v4.sql", str(ctx.exception))
        self.assertIn("supabase_migration_v6.sql", str(ctx.exception))


class TestFotosCloudSupabase(BaseSupabaseTest):
    def test_salvar_obter_e_listar_fotos_no_bucket(self) -> None:
        dados_foto = b"\xff\xd8\xff\xe0foto-fake"
        ref = database.salvar_foto_cloud(
            dados_foto, mime="image/jpeg", categoria="coroinha", nome="Ana.jpg"
        )
        prefixo_publico = (
            f"{SUPABASE_URL_TESTE}/storage/v1/object/public/fotos/coroinha/"
        )
        self.assertTrue(ref.startswith(prefixo_publico + "ana_"), ref)
        self.assertTrue(ref.endswith(".jpg"), ref)
        self.assertTrue(database.eh_foto_cloud(ref))
        self.assertFalse(database.eh_foto_cloud("fotos_coroinhas/ana.jpg"))
        self.assertFalse(database.eh_foto_cloud(None))
        self.assertFalse(database.eh_foto_cloud("supabase:foto:1"))
        self.assertEqual(database.obter_foto_cloud(ref), (dados_foto, "image/jpeg"))
        caminho_foto = ref.split("/fotos/", 1)[1]
        self.assertEqual(
            self.fake.storage["fotos"][caminho_foto], (dados_foto, "image/jpeg")
        )
        self.assertIn(
            ("POST", f"storage_upload:fotos/{caminho_foto}"), self.fake.chamadas
        )
        self.assertIsNone(
            database.obter_foto_cloud(
                prefixo_publico + "nao_existe.jpg"
            )
        )
        self.assertIsNone(database.obter_foto_cloud("fotos_coroinhas/ana.jpg"))

        ref_fundo = database.salvar_foto_cloud(
            b"png-fake", mime="image/png", categoria="fundo", nome="fundo bonito.png"
        )
        self.assertTrue(
            ref_fundo.startswith(
                f"{SUPABASE_URL_TESTE}/storage/v1/object/public/fotos/fundo/fundo_bonito_"
            ),
            ref_fundo,
        )
        self.assertTrue(ref_fundo.endswith(".png"))
        self.assertEqual(
            database.listar_fotos_cloud("fundo"),
            [{"ref": ref_fundo, "nome": "fundo_bonito.png", "mime": "image/png"}],
        )
        self.assertEqual(
            database.listar_fotos_cloud("coroinha"),
            [{"ref": ref, "nome": "ana.jpg", "mime": "image/jpeg"}],
        )
        self.assertEqual(database.listar_fotos_cloud("inexistente"), [])
        self.assertIn(("POST", "storage_list:fotos"), self.fake.chamadas)

        # Mesmo conteúdo e nome geram o mesmo caminho (upsert, sem duplicar).
        ref_denovo = database.salvar_foto_cloud(
            dados_foto, mime="image/jpeg", categoria="coroinha", nome="Ana.jpg"
        )
        self.assertEqual(ref_denovo, ref)
        self.assertEqual(len(self.fake.storage["fotos"]), 2)
        with self.assertRaises(ValueError):
            database.salvar_foto_cloud(b"")

    def test_bucket_ausente_gera_mensagem_clara(self) -> None:
        self.fake.storage.pop("fotos")
        with self.assertRaises(database.ErroBanco) as ctx:
            database.salvar_foto_cloud(
                b"foto", mime="image/jpeg", categoria="coroinha", nome="Ana"
            )
        self.assertIn("Bucket público 'fotos' não encontrado", str(ctx.exception))
        self.assertIn("supabase_schema.sql", str(ctx.exception))
        with self.assertRaises(database.ErroBanco) as ctx:
            database.listar_fotos_cloud("fundo")
        self.assertIn("Bucket público 'fotos' não encontrado", str(ctx.exception))

    def test_foto_cloud_no_cadastro_do_coroinha(self) -> None:
        ref = database.salvar_foto_cloud(
            b"foto-da-ana", mime="image/jpeg", categoria="coroinha", nome="Ana"
        )
        cid = database.adicionar_coroinha("Ana Clara", foto_path=ref)
        self.assertEqual(cid, 1)
        self.assertEqual(database.listar_coroinhas()[0]["foto_path"], ref)
        database.atualizar_status_coroinha(cid, False)
        self.assertEqual(database.listar_coroinhas(somente_ativos=True), [])


class TestSelecaoDeBackend(unittest.TestCase):
    def setUp(self) -> None:
        self._env = {
            k: os.environ.get(k)
            for k in ("SUPABASE_URL", "SUPABASE_KEY", "PASTORAL_DB_PATH")
        }
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp.name) / "local.db"
        os.environ["PASTORAL_DB_PATH"] = str(self.db_path)
        self._patch_segredo = mock.patch.object(
            database,
            "_ler_segredo",
            side_effect=lambda nome: (os.environ.get(nome) or "").strip() or None,
        )
        self._patch_segredo.start()

    def tearDown(self) -> None:
        self._patch_segredo.stop()
        for chave, valor in self._env.items():
            if valor is None:
                os.environ.pop(chave, None)
            else:
                os.environ[chave] = valor
        self._tmp.cleanup()

    def test_sem_credenciais_usa_sqlite_normalmente(self) -> None:
        os.environ.pop("SUPABASE_URL", None)
        os.environ.pop("SUPABASE_KEY", None)
        self.assertFalse(database.usando_supabase())
        self.assertEqual(database.backend_atual(), "sqlite")
        self.assertIn("SQLite", database.descricao_backend())
        database.init_db()
        self.assertTrue(self.db_path.exists())
        cid = database.adicionar_coroinha("Ana")
        self.assertEqual(database.listar_coroinhas()[0]["id"], cid)
        self.assertIsNone(
            database.obter_foto_cloud(
                f"{SUPABASE_URL_TESTE}/storage/v1/object/public/fotos/fundo/x.png"
            )
        )
        self.assertEqual(database.listar_fotos_cloud("fundo"), [])
        with self.assertRaises(database.ErroBanco):
            database.salvar_foto_cloud(b"abc")

    def test_credenciais_incompletas_geram_erro_claro(self) -> None:
        os.environ["SUPABASE_URL"] = SUPABASE_URL_TESTE
        os.environ.pop("SUPABASE_KEY", None)
        with self.assertRaises(database.ErroBanco) as ctx:
            database.usando_supabase()
        self.assertIn("incompleta", str(ctx.exception))

        os.environ.pop("SUPABASE_URL", None)
        os.environ["SUPABASE_KEY"] = SUPABASE_KEY_TESTE
        with self.assertRaises(database.ErroBanco):
            database.backend_atual()

    def test_st_secrets_tem_prioridade_quando_existe(self) -> None:
        os.environ.pop("SUPABASE_URL", None)
        os.environ.pop("SUPABASE_KEY", None)
        with mock.patch("streamlit.secrets") as segredos:
            segredos.get.side_effect = lambda nome: {
                "SUPABASE_URL": SUPABASE_URL_TESTE + "/",
                "SUPABASE_KEY": SUPABASE_KEY_TESTE,
            }.get(nome)
            self._patch_segredo.stop()
            try:
                self.assertEqual(
                    database._config_supabase(),
                    (SUPABASE_URL_TESTE, SUPABASE_KEY_TESTE),
                )
                self.assertTrue(database.usando_supabase())
            finally:
                self._patch_segredo.start()


class TestFormacaoPortalSupabase(BaseSupabaseTest):
    def test_verificar_conexao_tolera_tabelas_v9_ausentes(self) -> None:
        pedidos: list[str] = []
        original = self.fake.urlopen

        def urlopen_sem_v9(requisicao, timeout=None):
            parsed = urlparse.urlparse(requisicao.full_url)
            tabela = (
                parsed.path.split("/rest/v1/", 1)[-1].strip("/")
                if parsed.path.startswith("/rest/v1/")
                else ""
            )
            if requisicao.get_method() == "GET" and tabela in (
                "quiz_tentativas", "guia_progresso", "portal_links"
            ):
                pedidos.append(tabela)
                raise self.fake._erro(
                    requisicao, 404,
                    '{"code": "PGRST205", "message": "Could not find the table"}',
                )
            return original(requisicao, timeout=timeout)

        with mock.patch.object(
            supabase_backend.urlrequest, "urlopen", side_effect=urlopen_sem_v9
        ):
            supabase_backend.verificar_conexao()
        self.assertEqual(
            pedidos, ["quiz_tentativas", "guia_progresso", "portal_links"]
        )

    def test_tentativas_quiz_limite_diario_e_historico(self) -> None:
        ids = self._cadastrar()
        cid = ids["Ana"]
        r1 = database.registrar_tentativa_quiz(
            cid, "🌱 Primeiros Passos", 5, 5, erros=[1],
            quando=datetime(2027, 1, 1, 10, 0, 0),
        )
        r2 = database.registrar_tentativa_quiz(
            cid, "🌱 Primeiros Passos", 4, 5, erros=[2],
            quando=datetime(2027, 1, 1, 11, 0, 0),
        )
        r3 = database.registrar_tentativa_quiz(
            cid, "🔥 Desafio dos Veteranos / Cerimoniários", 5, 5,
            quando=datetime(2027, 1, 1, 12, 0, 0),
        )
        r4 = database.registrar_tentativa_quiz(
            cid, None, 5, 5, vale_pontos=False,
            quando=datetime(2027, 1, 1, 13, 0, 0),
        )
        self.assertEqual(
            [r["pontos_creditados"] for r in (r1, r2, r3, r4)],
            [5, 4, 1, 0],
        )
        self.assertEqual(r3["total_pontos"], 10)
        self.assertEqual(database.pontos_quiz_hoje(cid, "2027-01-01"), 10)
        ana = next(c for c in database.listar_coroinhas() if c["id"] == cid)
        self.assertEqual(ana["pontos_quiz"], 10)
        tentativas = database.listar_tentativas_quiz(cid)
        self.assertEqual([t["acertos"] for t in tentativas], [5, 4, 5, 5])
        self.assertEqual(tentativas[0]["erros"], [1])
        self.assertEqual(tentativas[3]["nivel"], "Todos os níveis")
        self.assertFalse(tentativas[3]["vale_pontos"])
        bruno = database.registrar_tentativa_quiz(
            ids["Bruno"], "🌱 Primeiros Passos", 5, 5,
            quando=datetime(2027, 1, 1, 14, 0, 0),
        )
        self.assertEqual(bruno["pontos_creditados"], 5)
        self.assertEqual(len(database.listar_tentativas_quiz()), 5)
        with self.assertRaises(ValueError):
            database.registrar_tentativa_quiz(9999, "Nível", 1, 5)
        with self.assertRaises(ValueError):
            database.registrar_tentativa_quiz(cid, "Nível", 1, 5, erros=[82])
        with self.assertRaises(ValueError):
            supabase_backend.registrar_tentativa_quiz(
                cid, "Nível", 6, 5,
                data_hora_iso="2027-01-01 10:00:00", data_iso="2027-01-01",
            )
        with self.assertRaises(ValueError):
            supabase_backend.registrar_tentativa_quiz(
                cid, "Nível", 1, 5, erros=[82],
                data_hora_iso="2027-01-01 10:00:00", data_iso="2027-01-01",
            )

    def test_falha_no_post_ou_patch_nao_deixa_pontos_ou_tentativa_orfa(self) -> None:
        ids = self._cadastrar()
        cid = ids["Ana"]
        self.fake.forcar_erro_em = (
            "POST", "quiz_tentativas", 500, '{"message": "falha simulada"}'
        )
        with self.assertRaises(database.ErroBanco):
            database.registrar_tentativa_quiz(
                cid, "Nível", 5, 5,
                quando=datetime(2027, 1, 1, 10, 0, 0),
            )
        self.assertEqual(database.listar_tentativas_quiz(cid), [])
        ana = next(c for c in database.listar_coroinhas() if c["id"] == cid)
        self.assertEqual(ana["pontos_quiz"], 0)

        self.fake.forcar_erro_em = (
            "PATCH", "coroinhas", 500, '{"message": "falha simulada"}'
        )
        with self.assertRaises(database.ErroBanco):
            database.registrar_tentativa_quiz(
                cid, "Nível", 5, 5,
                quando=datetime(2027, 1, 1, 11, 0, 0),
            )
        self.assertEqual(database.listar_tentativas_quiz(cid), [])
        ana = next(c for c in database.listar_coroinhas() if c["id"] == cid)
        self.assertEqual(ana["pontos_quiz"], 0)

        self.fake.forcar_erro_em = None
        resultado = database.registrar_tentativa_quiz(
            cid, "Nível", 5, 5,
            quando=datetime(2027, 1, 1, 12, 0, 0),
        )
        self.assertEqual(resultado["pontos_creditados"], 5)
        self.assertEqual(resultado["total_pontos"], 5)

    def test_progresso_guia_e_tokens_portal(self) -> None:
        ids = self._cadastrar()
        cid = ids["Ana"]
        self.assertEqual(database.obter_progresso_guia(cid), {})
        self.assertTrue(
            database.definir_progresso_guia(cid, "cores::verde", "estudei")
        )
        self.assertTrue(
            database.definir_progresso_guia(cid, "cores::roxo", "revisar")
        )
        self.assertEqual(
            database.obter_progresso_guia(cid),
            {"cores::verde": "estudei", "cores::roxo": "revisar"},
        )
        self.assertTrue(
            database.definir_progresso_guia(cid, "cores::verde", "revisar")
        )
        self.assertEqual(
            database.obter_progresso_guia(cid)["cores::verde"], "revisar"
        )
        self.assertFalse(
            database.definir_progresso_guia(cid, "cores::verde", None)
        )
        self.assertNotIn("cores::verde", database.obter_progresso_guia(cid))
        with self.assertRaises(ValueError):
            database.definir_progresso_guia(cid, "cores::verde", "invalido")
        with self.assertRaises(ValueError):
            database.definir_progresso_guia(9999, "cores::verde", "estudei")

        self.assertIsNone(database.obter_token_portal(cid))
        token1 = database.garantir_token_portal(cid)
        self.assertGreaterEqual(len(token1), 16)
        self.assertEqual(database.garantir_token_portal(cid), token1)
        self.assertEqual(
            database.coroinha_por_token_portal(token1)["nome"], "Ana Clara"
        )
        token2 = database.gerar_novo_token_portal(cid)
        self.assertNotEqual(token1, token2)
        self.assertIsNone(database.coroinha_por_token_portal(token1))
        self.assertEqual(database.coroinha_por_token_portal(token2)["id"], cid)
        with self.assertRaises(ValueError):
            database.garantir_token_portal(9999)
        with self.assertRaises(ValueError):
            database.gerar_novo_token_portal(9999)

    def test_excluir_coroinha_limpa_registros_v9(self) -> None:
        ids = self._cadastrar()
        cid = ids["Ana"]
        database.registrar_tentativa_quiz(cid, "Nível", 3, 5)
        database.definir_progresso_guia(cid, "cores::verde", "estudei")
        database.garantir_token_portal(cid)
        self.assertTrue(database.excluir_coroinha(cid))
        self.assertEqual(database.listar_tentativas_quiz(cid), [])
        self.assertEqual(database.obter_progresso_guia(cid), {})
        self.assertIsNone(database.obter_token_portal(cid))


class TestSacristiaSupabase(BaseSupabaseTest):
    def test_sobrepeliz_no_cadastro_supabase(self) -> None:
        cid = database.adicionar_coroinha(
            "Ana Clara", tamanho_tunica="M", tamanho_sobrepeliz="P"
        )
        ana = next(c for c in database.listar_coroinhas() if c["id"] == cid)
        self.assertEqual(ana["tamanho_tunica"], "M")
        self.assertEqual(ana["tamanho_sobrepeliz"], "P")
        self.assertTrue(database.atualizar_tamanho_sobrepeliz(cid, "GG"))
        ana = next(c for c in database.listar_coroinhas() if c["id"] == cid)
        self.assertEqual(ana["tamanho_sobrepeliz"], "GG")
        self.assertEqual(ana["tamanho_tunica"], "M")
        with self.assertRaises(ValueError):
            database.atualizar_tamanho_sobrepeliz(cid, "XG")

    def test_caixa_campos_historico_e_campanhas_supabase(self) -> None:
        cid = database.adicionar_campanha("Rifa", 500, "Meta", "2026-02-01", "2026-12-31")
        self.assertEqual(
            [c["id"] for c in database.listar_campanhas()], [cid]
        )
        self.assertTrue(database.atualizar_campanha(cid, ativo=False))
        self.assertEqual(database.listar_campanhas(somente_ativas=True), [])
        self.assertTrue(database.atualizar_campanha(cid, ativo=True, nome="Rifa 2"))
        self.assertEqual(database.listar_campanhas()[0]["nome"], "Rifa 2")

        mid = database.adicionar_movimento_caixa(
            "2026-02-01",
            "entrada",
            "Rifa",
            "150,50",
            "Maria",
            categoria="rifa",
            forma_pagamento="pix",
            comprovante="recibo.pdf",
            campanha_id=cid,
        )
        mov = database.obter_movimento_caixa(mid)
        self.assertEqual(mov["categoria"], "Rifa")
        self.assertEqual(mov["forma_pagamento"], "Pix")
        self.assertEqual(mov["comprovante"], "recibo.pdf")
        self.assertEqual(mov["campanha_id"], cid)
        self.assertTrue(mov["criado_em"])
        with self.assertRaises(ValueError):
            database.adicionar_movimento_caixa(
                "2026-02-01", "Entrada", "X", 10, campanha_id=999
            )
        with self.assertRaises(ValueError):
            database.atualizar_movimento_caixa(
                mid, "2026-02-01", "Entrada", "X", 10, campanha_id=999
            )

        self.assertTrue(
            database.atualizar_movimento_caixa(
                mid, "2026-02-02", "Entrada", "Rifa 2", 200,
                categoria="Evento", forma_pagamento="Dinheiro",
                campanha_id=None,
            )
        )
        self.assertFalse(
            database.atualizar_movimento_caixa(
                9999, "2026-02-02", "Entrada", "X", 10
            )
        )
        mov = database.obter_movimento_caixa(mid)
        self.assertEqual(mov["descricao"], "Rifa 2")
        self.assertEqual(mov["valor"], 200.0)
        self.assertIsNone(mov["campanha_id"])

        historico = database.listar_historico_caixa(mid)
        self.assertEqual([h["acao"] for h in historico], ["editado", "criado"])
        self.assertEqual(historico[0]["dados_anteriores"]["valor"], 150.5)
        self.assertEqual(historico[0]["dados_novos"]["valor"], 200.0)

        self.assertTrue(database.excluir_movimento_caixa(mid))
        self.assertFalse(database.excluir_movimento_caixa(mid))
        self.assertIsNone(database.obter_movimento_caixa(mid))
        self.assertEqual(
            [h["acao"] for h in database.listar_historico_caixa(mid)],
            ["excluido", "editado", "criado"],
        )

        outro = database.adicionar_movimento_caixa(
            "2026-02-03", "Entrada", "Doação", 50, campanha_id=cid
        )
        self.assertTrue(database.excluir_campanha(cid))
        self.assertFalse(database.excluir_campanha(cid))
        self.assertIsNone(database.obter_movimento_caixa(outro)["campanha_id"])

    def test_campanha_meta_zero_datas_e_edicao_parcial_supabase(self) -> None:
        cid = database.adicionar_campanha(
            "Sem meta", 0, "Descrição", "31/12/2026", "01/01/2027"
        )
        campanha = next(c for c in database.listar_campanhas() if c["id"] == cid)
        self.assertEqual(campanha["meta"], 0.0)
        self.assertEqual(campanha["data_inicio"], "2026-12-31")
        self.assertEqual(campanha["data_fim"], "2027-01-01")
        with self.assertRaises(ValueError):
            database.adicionar_campanha("X", 1, data_inicio="abc")
        with self.assertRaises(ValueError):
            database.adicionar_campanha("X", -1)
        self.assertTrue(database.atualizar_campanha(cid, meta=0))
        with self.assertRaises(ValueError):
            database.atualizar_campanha(cid, meta=-1)

        mid = database.adicionar_movimento_caixa(
            "2026-01-10",
            "Entrada",
            "Rifa",
            100,
            "Maria",
            categoria="Rifa",
            forma_pagamento="Pix",
            comprovante="recibo.pdf",
            campanha_id=cid,
        )
        self.assertTrue(
            database.atualizar_movimento_caixa(
                mid, "2026-01-11", "Entrada", "Rifa corrigida", 120
            )
        )
        mov = database.obter_movimento_caixa(mid)
        self.assertEqual(mov["valor"], 120.0)
        self.assertEqual(mov["responsavel"], "Maria")
        self.assertEqual(mov["categoria"], "Rifa")
        self.assertEqual(mov["forma_pagamento"], "Pix")
        self.assertEqual(mov["comprovante"], "recibo.pdf")
        self.assertEqual(mov["campanha_id"], cid)

        self.assertTrue(
            database.atualizar_movimento_caixa(
                mid, "2026-01-11", "Entrada", "Rifa", 120,
                responsavel=None, categoria=None, forma_pagamento="",
                comprovante="", campanha_id=None,
            )
        )
        mov = database.obter_movimento_caixa(mid)
        self.assertIsNone(mov["responsavel"])
        self.assertEqual(mov["categoria"], "Geral")
        self.assertEqual(mov["forma_pagamento"], "")
        self.assertEqual(mov["comprovante"], "")
        self.assertIsNone(mov["campanha_id"])

    def test_historico_supabase_falha_desfaz_edicao_e_exclusao(self) -> None:
        mid = database.adicionar_movimento_caixa(
            "2026-01-10", "Entrada", "Original", 100, "Maria", categoria="Rifa"
        )
        self.fake.forcar_erro_em = (
            "POST",
            "caixa_historico",
            500,
            '{"message": "falha"}',
        )
        with self.assertRaises(database.ErroBanco):
            database.atualizar_movimento_caixa(
                mid, "2026-01-11", "Entrada", "Alterado", 999
            )
        self.fake.forcar_erro_em = None
        mov = database.obter_movimento_caixa(mid)
        self.assertEqual(mov["descricao"], "Original")
        self.assertEqual(mov["valor"], 100.0)
        self.assertEqual(
            [h["acao"] for h in database.listar_historico_caixa(mid)],
            ["criado"],
        )

        self.fake.forcar_erro_em = (
            "DELETE",
            "caixa_pastoral",
            500,
            '{"message": "falha"}',
        )
        with self.assertRaises(database.ErroBanco):
            database.excluir_movimento_caixa(mid)
        self.fake.forcar_erro_em = None
        self.assertIsNotNone(database.obter_movimento_caixa(mid))
        self.assertEqual(
            [h["acao"] for h in database.listar_historico_caixa(mid)],
            ["criado"],
        )
        self.assertTrue(database.excluir_movimento_caixa(mid))
        self.assertEqual(
            [h["acao"] for h in database.listar_historico_caixa(mid)],
            ["excluido", "criado"],
        )

    def test_estoque_e_movimentacoes_vestes_supabase(self) -> None:
        ids = self._cadastrar()
        eid = database.definir_estoque_veste("Túnica", "m", 4, 1)
        self.assertEqual(eid, database.definir_estoque_veste("tunica", "M", 5, 2))
        database.definir_estoque_veste("Sobrepeliz", "P", 2, 0)
        estoque = database.listar_estoque_vestes()
        self.assertEqual(
            [(e["tipo_veste"], e["tamanho"], e["quantidade"], e["em_lavagem"]) for e in estoque],
            [("Túnica", "M", 5, 2), ("Sobrepeliz", "P", 2, 0)],
        )
        for invalido in (-1, 1.5, None, True, "abc"):
            with self.assertRaises(ValueError):
                database.definir_estoque_veste("Túnica", "M", invalido)
            with self.assertRaises(ValueError):
                database.definir_estoque_veste("Túnica", "M", 1, invalido)
        with self.assertRaises(ValueError):
            database.definir_estoque_veste("Sapato", "M", 1)
        with self.assertRaises(ValueError):
            database.definir_estoque_veste("Túnica", "XG", 1)

        m1 = database.registrar_movimentacao_veste(
            ids["Ana"], "Túnica", "M", "Retirada", "2026-02-01", "Bom", "Ok"
        )
        m2 = database.registrar_movimentacao_veste(
            ids["Bruno"], "Sobrepeliz", "P", "Devolução", "2026-02-02", "", ""
        )
        movs = database.listar_movimentacoes_vestes()
        self.assertEqual([m["id"] for m in movs], [m2, m1])
        self.assertEqual(movs[0]["nome"], "Bruno Souza")
        self.assertEqual(movs[0]["acao"], "Devolução")
        self.assertIsNone(movs[0]["estado_conservacao"])
        self.assertEqual(movs[1]["nome"], "Ana Clara")
        self.assertEqual(movs[1]["estado_conservacao"], "Bom")
        self.assertEqual(
            [m["id"] for m in database.listar_movimentacoes_vestes(ids["Ana"])],
            [m1],
        )
        with self.assertRaises(ValueError):
            database.registrar_movimentacao_veste(
                9999, "Túnica", "M", "Retirada"
            )
        with self.assertRaises(ValueError):
            database.registrar_movimentacao_veste(
                ids["Ana"], "Túnica", "M", "Perdida"
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
