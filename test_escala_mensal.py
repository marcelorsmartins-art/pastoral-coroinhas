# -*- coding: utf-8 -*-
"""Testes do gerador de escala mensal e do PDF mensal."""

from __future__ import annotations

import re
import unittest
from datetime import date

import escala_inteligente as ei
import escala_mensal as em


def coroinha(
    cid: int,
    nome: str,
    nivel: str = "Intermediário",
    restricao: str | None = None,
    indisponivel: object = None,
    ativo: int = 1,
    cargo: str | None = None,
) -> dict[str, object]:
    dados: dict[str, object] = {
        "id": cid,
        "nome": nome,
        "nivel_experiencia": nivel,
        "restricoes_dias": restricao,
        "indisponivel_ate": indisponivel,
        "ativo": ativo,
    }
    if cargo is not None:
        dados["cargo"] = cargo
    return dados


def contar_paginas_pdf(pdf: bytes) -> int:
    return len(re.findall(rb"/Type\s*/Page\b", pdf))


class TestDatasEDias(unittest.TestCase):
    def test_normalizar_dias_variados(self) -> None:
        self.assertEqual(em.normalizar_dias_semana("Domingo"), [6])
        self.assertEqual(em.normalizar_dias_semana("Domingos"), [6])
        self.assertEqual(em.normalizar_dias_semana("Sábados e Domingos"), [5, 6])
        self.assertEqual(em.normalizar_dias_semana(["Sábado", "Domingo"]), [5, 6])
        self.assertEqual(em.normalizar_dias_semana([6, 5, 6]), [5, 6])
        self.assertEqual(em.normalizar_dias_semana("Todos os dias"), list(range(7)))
        self.assertEqual(em.normalizar_dias_semana("segunda-feira"), [0])

    def test_normalizar_dias_invalidos(self) -> None:
        with self.assertRaises(ValueError):
            em.normalizar_dias_semana([])
        with self.assertRaises(ValueError):
            em.normalizar_dias_semana("Feriado")
        with self.assertRaises(ValueError):
            em.normalizar_dias_semana([9])

    def test_datas_do_mes_domingos_e_sabados(self) -> None:
        domingos = em.datas_do_mes(2026, 1, "Domingo")
        self.assertEqual(
            domingos,
            [date(2026, 1, 4), date(2026, 1, 11), date(2026, 1, 18), date(2026, 1, 25)],
        )
        fim_de_semana = em.datas_do_mes(2026, 1, ["Sábado", "Domingo"])
        self.assertEqual(len(fim_de_semana), 9)
        self.assertEqual(fim_de_semana[0], date(2026, 1, 3))
        self.assertEqual(fim_de_semana[-1], date(2026, 1, 31))

    def test_datas_do_mes_validacoes(self) -> None:
        with self.assertRaises(ValueError):
            em.datas_do_mes(2026, 13, "Domingo")
        with self.assertRaises(ValueError):
            em.datas_do_mes("abc", 1, "Domingo")
        self.assertEqual(em.ultimo_dia_do_mes(2024, 2), date(2024, 2, 29))

    def test_chave_semana_agrupa_sabado_e_domingo(self) -> None:
        sabado = date(2026, 1, 17)
        domingo = date(2026, 1, 18)
        proximo_domingo = date(2026, 1, 25)
        self.assertEqual(em.chave_semana(sabado), domingo)
        self.assertEqual(em.chave_semana(domingo), domingo)
        self.assertEqual(em.chave_semana(proximo_domingo), proximo_domingo)
        self.assertEqual(
            (em.chave_semana(proximo_domingo) - em.chave_semana(domingo)).days, 7
        )
        self.assertEqual(em.chave_semana(date(2026, 1, 12)), domingo)


class TestGerarEscalaMensal(unittest.TestCase):
    def test_preenche_nove_funcoes_sem_repetir_e_sem_iniciante_no_missal(self) -> None:
        coroinhas = [
            coroinha(1, "Ana", nivel="Iniciante"),
            coroinha(2, "Bia", nivel="Iniciante"),
            *[coroinha(i, f"Coroinha {i:02d}") for i in range(3, 17)],
        ]
        resultado = em.gerar_escala_mensal(coroinhas, {}, 2026, 1, "Domingo")
        self.assertEqual(resultado["ano"], 2026)
        self.assertEqual(resultado["mes"], 1)
        self.assertEqual(len(resultado["linhas"]), 4)
        self.assertEqual(tuple(resultado["funcoes"]), em.FUNCOES_MENSAIS)
        self.assertEqual(resultado["avisos"], [])

        niveis = {c["nome"]: c["nivel_experiencia"] for c in coroinhas}
        iniciantes_usados = set()
        for linha in resultado["linhas"]:
            self.assertEqual(linha["dia_semana"], "Domingo")
            funcoes = linha["funcoes"]
            self.assertEqual(set(funcoes.keys()), set(em.FUNCOES_MENSAIS))
            self.assertTrue(all(funcoes.values()), linha)
            self.assertEqual(
                len(em.dividir_nomes_celula(funcoes["Ceruferários (Entrada / Evangelho)"])),
                4,
            )
            self.assertEqual(
                len(em.dividir_nomes_celula(funcoes["Ofertório"])),
                3,
            )
            nomes = [
                nome
                for valor in funcoes.values()
                for nome in em.dividir_nomes_celula(valor)
            ]
            self.assertEqual(len(nomes), 14, linha)
            self.assertEqual(len(nomes), len(set(nomes)), "repetiu na mesma missa")
            self.assertNotEqual(niveis[funcoes["Librífero"]], "Iniciante")
            velas_e_ofertorio = set(
                em.dividir_nomes_celula(
                    funcoes["Ceruferários (Entrada / Evangelho)"]
                )
                + em.dividir_nomes_celula(funcoes["Ofertório"])
            )
            for nome in nomes:
                if niveis[nome] == "Iniciante":
                    iniciantes_usados.add(nome)
                    self.assertIn(nome, velas_e_ofertorio, linha)
        self.assertEqual(iniciantes_usados, {"Ana", "Bia"})

    def test_respeita_restricoes_dia_ferias_e_inativos(self) -> None:
        coroinhas = [
            coroinha(1, "Ana", restricao="Apenas Domingos"),
            coroinha(2, "Bia", restricao="Apenas Sábados"),
            coroinha(3, "Caio", indisponivel=date(2026, 1, 20)),
            coroinha(4, "Duda", ativo=0),
            *[coroinha(i, f"Coroinha {i:02d}") for i in range(5, 13)],
        ]
        resultado = em.gerar_escala_mensal(
            coroinhas, {}, 2026, 1, ["Sábado", "Domingo"]
        )
        self.assertEqual(len(resultado["linhas"]), 9)
        por_nome = {c["nome"]: c for c in coroinhas}
        for linha in resultado["linhas"]:
            dados = linha["data"]
            nomes = [
                nome
                for valor in linha["funcoes"].values()
                for nome in em.dividir_nomes_celula(valor)
            ]
            self.assertNotIn("Duda", nomes)
            for nome in nomes:
                self.assertTrue(
                    ei.coroinha_disponivel(por_nome[nome], dados),
                    (dados, nome),
                )
            if dados.weekday() == 5:  # sábado
                self.assertNotIn("Ana", nomes)
            else:
                self.assertNotIn("Bia", nomes)
            if dados <= date(2026, 1, 20):
                self.assertNotIn("Caio", nomes)

        datas_com_caio = [
            linha["data"]
            for linha in resultado["linhas"]
            if "Caio"
            in [
                nome
                for valor in linha["funcoes"].values()
                for nome in em.dividir_nomes_celula(valor)
            ]
        ]
        self.assertTrue(datas_com_caio, "Caio deveria voltar após as férias")
        self.assertTrue(all(d > date(2026, 1, 20) for d in datas_com_caio))

    def test_iniciantes_sem_qualificado_deixam_missal_vazio_com_aviso(self) -> None:
        coroinhas = [
            coroinha(i, f"Iniciante {i}", nivel="Iniciante") for i in range(1, 10)
        ]
        resultado = em.gerar_escala_mensal(
            coroinhas, {}, 2026, 1, "Domingo"
        )
        primeira = resultado["linhas"][0]
        self.assertEqual(primeira["funcoes"]["Librífero"], "")
        preenchidas = [
            nome
            for valor in primeira["funcoes"].values()
            for nome in em.dividir_nomes_celula(valor)
        ]
        # 9 iniciantes: Ceruferários (4), Ofertório (3) e 2 em funções simples.
        self.assertEqual(len(preenchidas), 9)
        self.assertEqual(len(set(preenchidas)), 9)
        velas = em.dividir_nomes_celula(
            primeira["funcoes"]["Ceruferários (Entrada / Evangelho)"]
        )
        ofertorio = em.dividir_nomes_celula(primeira["funcoes"]["Ofertório"])
        self.assertEqual(len(velas), 4)
        self.assertEqual(len(ofertorio), 3)
        self.assertEqual(len(set(velas + ofertorio)), 7)
        self.assertTrue(any("Librífero" in aviso for aviso in resultado["avisos"]))
        self.assertTrue(any("Iniciante" in aviso for aviso in resultado["avisos"]))

    def test_iniciantes_priorizados_mesmo_com_historico_alto(self) -> None:
        coroinhas = [
            coroinha(1, "Ana", nivel="Iniciante"),
            coroinha(2, "Bia", nivel="Iniciante"),
            *[
                coroinha(i, f"Coroinha {i:02d}", nivel="Intermediário")
                for i in range(3, 17)
            ],
        ]
        ranking = {1: 90, 2: 80, **{i: 0 for i in range(3, 17)}}
        resultado = em.gerar_escala_mensal(coroinhas, ranking, 2026, 1, "Domingo")
        for linha in resultado["linhas"]:
            funcoes = linha["funcoes"]
            velas = em.dividir_nomes_celula(
                funcoes["Ceruferários (Entrada / Evangelho)"]
            )
            ofertorio = em.dividir_nomes_celula(funcoes["Ofertório"])
            self.assertIn("Ana", velas)
            self.assertIn("Bia", velas)
            self.assertEqual(len(velas), 4)
            self.assertEqual(len(ofertorio), 3)
            for nome in ("Ana", "Bia"):
                for funcao, valor in funcoes.items():
                    if funcao in (
                        "Ceruferários (Entrada / Evangelho)",
                        "Ofertório",
                    ):
                        continue
                    self.assertNotIn(
                        nome, em.dividir_nomes_celula(valor), (nome, funcao)
                    )

    def test_iniciantes_excedentes_vai_para_simples_nunca_complexas(self) -> None:
        coroinhas = [
            *[
                coroinha(i, f"Iniciante {i:02d}", nivel="Iniciante")
                for i in range(1, 10)
            ],
            *[
                coroinha(i, f"Experiente {i:02d}", nivel="Experiente")
                for i in range(10, 15)
            ],
        ]
        resultado = em.gerar_escala_mensal(coroinhas, {}, 2026, 1, "Domingo")
        for linha in resultado["linhas"]:
            funcoes = linha["funcoes"]
            iniciantes = {f"Iniciante {i:02d}" for i in range(1, 10)}
            velas = set(
                em.dividir_nomes_celula(
                    funcoes["Ceruferários (Entrada / Evangelho)"]
                )
            )
            ofertorio = set(em.dividir_nomes_celula(funcoes["Ofertório"]))
            self.assertEqual(len(velas), 4)
            self.assertEqual(len(ofertorio), 3)
            self.assertEqual(len((velas | ofertorio) & iniciantes), 7)
            for funcao in ei.FUNCOES_COMPLEXAS:
                if funcao not in funcoes:
                    continue
                self.assertTrue(
                    iniciantes.isdisjoint(
                        em.dividir_nomes_celula(funcoes[funcao])
                    ),
                    (linha["data"], funcao),
                )

    def test_um_qualificado_cobre_missal_e_iniciantes_as_simples(self) -> None:
        coroinhas = [
            coroinha(i, f"Iniciante {i}", nivel="Iniciante") for i in range(1, 14)
        ] + [coroinha(14, "Experiente", nivel="Experiente")]
        resultado = em.gerar_escala_mensal(
            coroinhas, {}, 2026, 1, "Domingo"
        )
        funcoes = resultado["linhas"][0]["funcoes"]
        self.assertEqual(funcoes["Librífero"], "Experiente")
        self.assertTrue(all(funcoes.values()))
        self.assertEqual(resultado["avisos"], [])

    def test_funcoes_complexas_reservam_qualificados(self) -> None:
        coroinhas = [
            coroinha(1, "Ana", nivel="Iniciante"),
            coroinha(2, "Bia", nivel="Intermediário"),
            coroinha(3, "Caio", nivel="Experiente"),
        ]
        resultado = em.gerar_escala_mensal(
            coroinhas,
            {},
            2026,
            1,
            "Domingo",
            funcoes=["Cruciferário", "Librífero", "Turiferário"],
        )
        funcoes = resultado["linhas"][0]["funcoes"]
        self.assertIn(funcoes["Librífero"], ("Bia", "Caio"))
        self.assertIn(funcoes["Turiferário"], ("Bia", "Caio"))
        self.assertNotEqual(funcoes["Librífero"], funcoes["Turiferário"])
        self.assertEqual(funcoes["Cruciferário"], "Ana")

    def test_rodizio_evita_repetir_em_fins_de_semana_consecutivos(self) -> None:
        coroinhas = [
            coroinha(i, f"Coroinha {i:02d}") for i in range(1, 29)
        ]
        resultado = em.gerar_escala_mensal(coroinhas, {}, 2026, 1, "Domingo")
        datas = [linha["data"] for linha in resultado["linhas"]]
        self.assertEqual(datas[:3], [date(2026, 1, 4), date(2026, 1, 11), date(2026, 1, 18)])
        conjuntos = [
            {
                nome
                for valor in linha["funcoes"].values()
                for nome in em.dividir_nomes_celula(valor)
            }
            for linha in resultado["linhas"]
        ]
        self.assertTrue(all(len(conjunto) == 14 for conjunto in conjuntos))
        for indice in range(len(conjuntos) - 1):
            self.assertEqual(
                conjuntos[indice] & conjuntos[indice + 1],
                set(),
                f"repetiu entre {datas[indice]} e {datas[indice + 1]}",
            )

    def test_rodizio_usa_repeticao_apenas_quando_necessario(self) -> None:
        coroinhas = [coroinha(i, f"Nome {i:02d}") for i in range(1, 22)]
        resultado = em.gerar_escala_mensal(coroinhas, {}, 2026, 1, "Domingo")
        primeira = {
            nome
            for valor in resultado["linhas"][0]["funcoes"].values()
            for nome in em.dividir_nomes_celula(valor)
        }
        segunda = {
            nome
            for valor in resultado["linhas"][1]["funcoes"].values()
            for nome in em.dividir_nomes_celula(valor)
        }
        self.assertEqual(len(primeira), 14)
        self.assertEqual(len(segunda), 14)
        todos = {c["nome"] for c in coroinhas}
        disponiveis_semana2 = todos - primeira
        self.assertEqual(len(disponiveis_semana2), 7)
        self.assertTrue(disponiveis_semana2.issubset(segunda))
        self.assertEqual(len(primeira & segunda), 7)

    def test_mesmo_fim_de_semana_evita_repetir_sabado_e_domingo(self) -> None:
        coroinhas = [coroinha(i, f"Nome {i:02d}") for i in range(1, 31)]
        resultado = em.gerar_escala_mensal(
            coroinhas, {}, 2026, 8, ["Sábado", "Domingo"]
        )
        datas = [linha["data"] for linha in resultado["linhas"]]
        nomes = [
            {
                nome
                for valor in linha["funcoes"].values()
                for nome in em.dividir_nomes_celula(valor)
            }
            for linha in resultado["linhas"]
        ]
        # Agosto/2026 começa no sábado (01/08) e domingo (02/08).
        self.assertEqual(datas[:2], [date(2026, 8, 1), date(2026, 8, 2)])
        sabado, domingo = 0, 1
        self.assertEqual(nomes[sabado] & nomes[domingo], set())
        proximo_sabado = datas.index(date(2026, 8, 8))
        usados_ate_domingo = nomes[sabado] | nomes[domingo]
        nunca_usados = {c["nome"] for c in coroinhas} - usados_ate_domingo
        self.assertEqual(len(nunca_usados), 2)
        self.assertTrue(nunca_usados.issubset(nomes[proximo_sabado]))

    def test_prioriza_quem_serviu_menos_no_historico(self) -> None:
        coroinhas = [
            coroinha(1, "Ana"),
            coroinha(2, "Bia"),
            coroinha(3, "Caio"),
        ]
        resultado = em.gerar_escala_mensal(
            coroinhas, {1: 5, 2: 1, 3: 3}, 2026, 1, "Domingo", funcoes=["Cruciferário"]
        )
        escolhidos = [linha["funcoes"]["Cruciferário"] for linha in resultado["linhas"][:3]]
        # 1ª: Bia (menos serviu); 2ª: Caio (não repete a anterior e serviu
        # menos que Ana); 3ª: Bia (não está na semana anterior e tem o menor
        # total acumulado, 2, contra 5 de Ana).
        self.assertEqual(escolhidos, ["Bia", "Caio", "Bia"])

    def test_distribui_igualmente_entre_quem_tem_mesmo_historico(self) -> None:
        coroinhas = [
            coroinha(1, "Ana"),
            coroinha(2, "Bia"),
            coroinha(3, "Caio"),
        ]
        resultado = em.gerar_escala_mensal(
            coroinhas, {1: 0, 2: 0, 3: 0}, 2026, 1, "Domingo", funcoes=["Cruciferário"]
        )
        escolhidos = [linha["funcoes"]["Cruciferário"] for linha in resultado["linhas"][:3]]
        self.assertEqual(escolhidos, ["Ana", "Bia", "Caio"])

    def test_funcoes_vazias_quando_faltam_coroinhas(self) -> None:
        coroinhas = [coroinha(1, "Ana"), coroinha(2, "Bia")]
        resultado = em.gerar_escala_mensal(coroinhas, {}, 2026, 1, "Domingo")
        funcoes = resultado["linhas"][0]["funcoes"]
        preenchidas = [n for n in funcoes.values() if n]
        self.assertEqual(len(preenchidas), 2)
        self.assertEqual(len(set(preenchidas)), 2)
        self.assertTrue(resultado["avisos"])

    def test_cerimoniarios_tem_prioridade_nas_funcoes_de_lideranca(self) -> None:
        coroinhas = [
            coroinha(1, "Clara", nivel="Iniciante", cargo="Cerimoniário(a)"),
            coroinha(2, "Duda", nivel="Iniciante", cargo="Cerimoniário(a)"),
            *[
                coroinha(i, f"Coroinha {i:02d}", nivel="Intermediário")
                for i in range(3, 17)
            ],
        ]
        ranking = {1: 90, 2: 80, **{i: 0 for i in range(3, 17)}}
        resultado = em.gerar_escala_mensal(coroinhas, ranking, 2026, 1, "Domingo")
        funcoes = resultado["linhas"][0]["funcoes"]
        self.assertEqual(
            {funcoes["Librífero"], funcoes["Portador da comunhão"]},
            {"Clara", "Duda"},
        )
        velas = em.dividir_nomes_celula(
            funcoes["Ceruferários (Entrada / Evangelho)"]
        )
        self.assertNotIn("Clara", velas)
        self.assertNotIn("Duda", velas)


class TestValidarEscalaMensal(unittest.TestCase):
    def setUp(self) -> None:
        self.coroinhas = [
            coroinha(1, "Ana", nivel="Iniciante"),
            coroinha(2, "Bia", restricao="Apenas Domingos"),
            coroinha(3, "Caio", indisponivel=date(2026, 1, 10)),
            coroinha(4, "Duda", ativo=0),
        ]

    def test_alertas_de_regras(self) -> None:
        registros = [
            {
                "data": date(2026, 1, 4),
                "funcoes": {
                    "Librífero": "Ana",
                    "Cruciferário": "Bia",
                    "Microfone": "Bia",
                    "Intenções": "Caio",
                    "Credência": "Duda",
                    "Ofertório": "Fantasma",
                },
            }
        ]
        avisos = em.validar_escala_mensal(self.coroinhas, registros)
        texto = "\n".join(avisos)
        self.assertIn("Iniciante em Librífero", texto)
        self.assertIn("mais de uma função", texto)
        self.assertIn("indisponível", texto)
        self.assertIn("inativo", texto)
        self.assertIn("não está cadastrado", texto)
        self.assertTrue(texto.count("04/01") >= 4)

    def test_alerta_fins_de_semana_consecutivos(self) -> None:
        registros = [
            {"data": date(2026, 1, 4), "funcoes": {"Cruciferário": "Bia"}},
            {"data": date(2026, 1, 11), "funcoes": {"Cruciferário": "Bia"}},
            {"data": date(2026, 1, 18), "funcoes": {"Cruciferário": "Bia"}},
        ]
        avisos = em.validar_escala_mensal(self.coroinhas, registros)
        consecutivos = [a for a in avisos if "fins de semana consecutivos" in a]
        self.assertEqual(len(consecutivos), 2)
        self.assertTrue(any("04/01" in a and "11/01" in a for a in consecutivos))
        self.assertTrue(any("11/01" in a and "18/01" in a for a in consecutivos))

    def test_escala_valida_nao_gera_alertas(self) -> None:
        registros = [
            {"data": date(2026, 1, 4), "funcoes": {"Librífero": "Bia", "Cruciferário": "Ana"}},
            {"data": date(2026, 1, 18), "funcoes": {"Librífero": "Bia", "Cruciferário": "Ana"}},
        ]
        self.assertEqual(
            em.validar_escala_mensal(self.coroinhas, registros), []
        )

    def test_funcoes_com_varios_nomes_sao_validadas_individualmente(self) -> None:
        registros = [
            {
                "data": date(2026, 1, 4),
                "funcoes": {
                    "Ceruferários (Entrada / Evangelho)": "Ana / Bia / Caio / Duda",
                    "Ofertório": "Ana / Bia / Fantasma",
                },
            }
        ]
        avisos = em.validar_escala_mensal(self.coroinhas, registros)
        texto = "\n".join(avisos)
        self.assertIn("Duda está inativo", texto)
        self.assertIn("Fantasma", texto)
        # Ana aparece em Ceruferários e Ofertório na mesma missa.
        self.assertIn("Ana aparece em mais de uma função", texto)
        self.assertNotIn("Ana / Bia", texto)

    def test_dividir_nomes_celula_aceita_texto_lista_e_placeholders(self) -> None:
        self.assertEqual(
            em.dividir_nomes_celula("Ana Clara / Bia /  / "),
            ["Ana Clara", "Bia"],
        )
        self.assertEqual(em.dividir_nomes_celula(["Ana", "Bia"]), ["Ana", "Bia"])
        self.assertEqual(em.dividir_nomes_celula(em.PLACEHOLDER_VAZIO), [])
        self.assertEqual(em.dividir_nomes_celula(None), [])


class TestPdfMensal(unittest.TestCase):
    def _resultado(self, dias: object = "Domingo") -> dict:
        coroinhas = [
            coroinha(1, "Ana Clara", nivel="Experiente"),
            *[coroinha(i, f"Coroinha {i:02d}") for i in range(2, 13)],
        ]
        return em.gerar_escala_mensal(coroinhas, {}, 2026, 1, dias)

    def test_gera_pdf_valido_em_uma_pagina(self) -> None:
        resultado = self._resultado("Domingo")
        pdf = em.gerar_pdf_mensal(
            resultado["linhas"],
            2026,
            1,
            capela="Capela São Sebastião",
            funcoes=resultado["funcoes"],
        )
        self.assertTrue(pdf.startswith(b"%PDF-"))
        self.assertIn(b"%%EOF", pdf[-64:])
        self.assertGreater(len(pdf), 4000)
        self.assertEqual(contar_paginas_pdf(pdf), 1)

    def test_gera_pdf_com_varias_paginas_para_todos_os_dias(self) -> None:
        resultado = self._resultado("Todos os dias")
        self.assertEqual(len(resultado["linhas"]), 31)
        pdf = em.gerar_pdf_mensal(
            resultado["linhas"],
            2026,
            1,
            funcoes=resultado["funcoes"],
            cor_principal="#1e3a8a",
            cor_escura="#0f172a",
            cor_destaque="#f59e0b",
            cor_fundo="#f1f5f9",
            cor_clara="#dbeafe",
        )
        self.assertTrue(pdf.startswith(b"%PDF-"))
        self.assertGreaterEqual(contar_paginas_pdf(pdf), 2)

    def test_aceita_registros_editados_com_placeholder_e_validacoes(self) -> None:
        registros = [
            {
                "data": date(2026, 1, 4),
                "dia_semana": "Domingo",
                "funcoes": {
                    "Procissão": "Ana Clara",
                    "Cruciferário": em.PLACEHOLDER_VAZIO,
                    "Microfone": "Bia",
                },
            }
        ]
        pdf = em.gerar_pdf_mensal(registros, 2026, 1)
        self.assertTrue(pdf.startswith(b"%PDF-"))
        with self.assertRaises(ValueError):
            em.gerar_pdf_mensal([], 2026, 1)
        with self.assertRaises(ValueError):
            em.gerar_pdf_mensal([{"data": "invalida"}], 2026, 1)
        with self.assertRaises(ValueError):
            em.gerar_pdf_mensal(registros, 2026, 13)

    def test_pdf_mensal_usa_nome_curto_na_exibicao(self) -> None:
        registros = em._preparar_registros_pdf(
            [
                {
                    "data": date(2026, 1, 4),
                    "dia_semana": "Domingo",
                    "funcoes": {
                        "Procissão": "Amanda Maria Nuscitelli Gaça",
                        "Cruciferário": "Gabriele Moreira Santos da Silva",
                        "Librífero": "Ana Clara",
                        "Credência": em.PLACEHOLDER_VAZIO,
                    },
                }
            ],
            ["Procissão", "Cruciferário", "Librífero", "Credência"],
        )
        self.assertEqual(
            registros[0]["funcoes"]["Procissão"], "Amanda Maria Gaça"
        )
        self.assertEqual(
            registros[0]["funcoes"]["Cruciferário"],
            "Gabriele Moreira da Silva",
        )
        self.assertEqual(registros[0]["funcoes"]["Librífero"], "Ana Clara")
        self.assertEqual(registros[0]["funcoes"]["Credência"], "")

    def test_pdf_mensal_abrevia_cada_nome_em_funcao_com_varios(self) -> None:
        registros = em._preparar_registros_pdf(
            [
                {
                    "data": date(2026, 1, 4),
                    "dia_semana": "Domingo",
                    "funcoes": {
                        "Ceruferários (Entrada / Evangelho)": (
                            "Alana Camile Soares / Amanda Maria Nuscitelli Gaça / "
                            "Ana Luiza Leal Kotchi / Gabriele Moreira Santos da Silva"
                        ),
                        "Ofertório": "Alan Otávio Soares / Enzo Vaz Bonfim / Ester Ribeiro Nichetti",
                    },
                }
            ],
            ["Ceruferários (Entrada / Evangelho)", "Ofertório"],
        )
        self.assertEqual(
            registros[0]["funcoes"]["Ceruferários (Entrada / Evangelho)"],
            "Alana Camile Soares / Amanda Maria Gaça / "
            "Ana Luiza Kotchi / Gabriele Moreira da Silva",
        )
        self.assertEqual(
            registros[0]["funcoes"]["Ofertório"],
            "Alan Otávio Soares / Enzo Vaz Bonfim / "
            "Ester Ribeiro Nichetti",
        )

    def test_pdf_mensal_diferencia_nomes_com_mesma_abreviacao(self) -> None:
        registros = em._preparar_registros_pdf(
            [
                {
                    "data": date(2026, 1, 4),
                    "dia_semana": "Domingo",
                    "funcoes": {
                        "Cerimoniário": "Ana Luiza Leal Kotchi",
                        "Leitura 1": "Ana Luiza Ribeiro Nichetti",
                    },
                },
                {
                    "data": date(2026, 1, 11),
                    "dia_semana": "Domingo",
                    "funcoes": {
                        "Cerimoniário": "Ana Luiza Ribeiro Nichetti",
                        "Leitura 1": "Ana Luiza Leal Kotchi",
                    },
                },
            ],
            ["Cerimoniário", "Leitura 1"],
        )
        self.assertEqual(
            registros[0]["funcoes"]["Cerimoniário"], "Ana Luiza Kotchi"
        )
        self.assertEqual(
            registros[0]["funcoes"]["Leitura 1"], "Ana Luiza Nichetti"
        )
        self.assertEqual(
            registros[1]["funcoes"]["Cerimoniário"], "Ana Luiza Nichetti"
        )
        self.assertEqual(
            registros[1]["funcoes"]["Leitura 1"], "Ana Luiza Kotchi"
        )

    def test_pdf_mensal_usa_nome_completo_em_colisao_real(self) -> None:
        registros = em._preparar_registros_pdf(
            [
                {
                    "data": date(2026, 1, 4),
                    "dia_semana": "Domingo",
                    "funcoes": {
                        "Cerimoniário": "Ana Luiza Leal Kotchi",
                        "Leitura 1": "Ana Luiza Maria Kotchi",
                    },
                }
            ],
            ["Cerimoniário", "Leitura 1"],
        )
        self.assertEqual(
            registros[0]["funcoes"]["Cerimoniário"], "Ana Luiza Leal Kotchi"
        )
        self.assertEqual(
            registros[0]["funcoes"]["Leitura 1"], "Ana Luiza Maria Kotchi"
        )

    def test_nome_arquivo_pdf_seguro(self) -> None:
        self.assertEqual(
            em.nome_arquivo_pdf_mensal(2026, 1, "Capela São Sebastião"),
            "escala_mensal_2026_01_capela_sao_sebastiao.pdf",
        )
        self.assertTrue(em.nome_arquivo_pdf_mensal(2026, 12, "").endswith(".pdf"))


if __name__ == "__main__":
    unittest.main()
