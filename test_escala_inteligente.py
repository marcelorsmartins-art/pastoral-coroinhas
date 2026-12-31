# -*- coding: utf-8 -*-
"""Testes das regras de disponibilidade e sugestão de escala."""

from __future__ import annotations

import unittest
from datetime import date

import escala_inteligente as ei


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


class TestDisponibilidade(unittest.TestCase):
    def test_sem_restricao_esta_disponivel(self) -> None:
        c = coroinha(1, "Ana")
        self.assertTrue(ei.coroinha_disponivel(c, date(2026, 1, 18)))
        self.assertEqual(ei.motivos_indisponibilidade(c, date(2026, 1, 18)), [])

    def test_indisponivel_ate_bloqueia_ate_a_data_inclusive(self) -> None:
        c = coroinha(1, "Ana", indisponivel=date(2026, 1, 18))
        self.assertFalse(ei.coroinha_disponivel(c, date(2026, 1, 18)))
        self.assertFalse(ei.coroinha_disponivel(c, date(2026, 1, 10)))
        self.assertTrue(ei.coroinha_disponivel(c, date(2026, 1, 19)))
        motivos = ei.motivos_indisponibilidade(c, date(2026, 1, 10))
        self.assertEqual(motivos, ["✈️ Indisponível até 18/01"])

    def test_indisponivel_aceita_string_iso(self) -> None:
        c = coroinha(1, "Ana", indisponivel="2026-12-31")
        self.assertFalse(ei.coroinha_disponivel(c, date(2026, 12, 31)))
        self.assertTrue(ei.coroinha_disponivel(c, date(2027, 1, 1)))

    def test_restricao_apenas_domingos(self) -> None:
        c = coroinha(1, "Ana", restricao="Apenas Domingos")
        self.assertTrue(ei.coroinha_disponivel(c, date(2026, 1, 18)))  # domingo
        self.assertFalse(ei.coroinha_disponivel(c, date(2026, 1, 17)))  # sábado
        self.assertFalse(ei.coroinha_disponivel(c, date(2026, 1, 14)))  # quarta
        self.assertEqual(
            ei.motivos_indisponibilidade(c, date(2026, 1, 17)),
            ["📆 Apenas Domingos"],
        )

    def test_restricao_apenas_sabados(self) -> None:
        c = coroinha(1, "Ana", restricao="Apenas Sábados")
        self.assertTrue(ei.coroinha_disponivel(c, date(2026, 1, 17)))  # sábado
        self.assertFalse(ei.coroinha_disponivel(c, date(2026, 1, 18)))  # domingo
        self.assertFalse(ei.coroinha_disponivel(c, date(2026, 1, 14)))

    def test_todos_os_dias_e_texto_antigo(self) -> None:
        for restricao in (None, "", "Todos os dias", "todos os dias"):
            c = coroinha(1, "Ana", restricao=restricao)
            for data in (date(2026, 1, 14), date(2026, 1, 17), date(2026, 1, 18)):
                self.assertTrue(ei.coroinha_disponivel(c, data), (restricao, data))

    def test_combina_viagem_e_dia_da_semana(self) -> None:
        c = coroinha(
            1, "Ana", restricao="Apenas Domingos", indisponivel=date(2026, 1, 20)
        )
        motivos = ei.motivos_indisponibilidade(c, date(2026, 1, 17))
        self.assertEqual(len(motivos), 2)
        self.assertIn("✈️ Indisponível até 20/01", motivos)
        self.assertIn("📆 Apenas Domingos", motivos)
        # No domingo depois da viagem fica disponível.
        self.assertTrue(ei.coroinha_disponivel(c, date(2026, 1, 25)))

    def test_classificar_disponibilidade(self) -> None:
        self.assertEqual(ei.classificar_disponibilidade(None), "Todos os dias")
        self.assertEqual(
            ei.classificar_disponibilidade("apenas sabados"), "Apenas Sábados"
        )
        self.assertEqual(
            ei.classificar_disponibilidade("Apenas Domingos"), "Apenas Domingos"
        )


class TestSugerirEscala(unittest.TestCase):
    FUNCOES_COMUM = [
        "Procissão", "Cruciferário", "Microfone", "Librífero", "Intenções",
        "Ceruferários (Entrada / Evangelho)", "Credência", "Portador da comunhão", "Ofertório",
    ]
    FUNCOES_SOLENE = FUNCOES_COMUM + [
        "Turiferário", "Naveteiro", "2º Librífero", "Báculo", "Mitra", "Cerimoniário",
    ]

    def test_prioriza_quem_serviu_menos_e_nao_repete(self) -> None:
        coroinhas = [
            coroinha(1, "Ana", nivel="Experiente"),
            coroinha(2, "Bia", nivel="Intermediário"),
            coroinha(3, "Caio", nivel="Intermediário"),
        ]
        ranking = {1: 5, 2: 1, 3: 3}
        sugestao = ei.sugerir_escala(
            coroinhas, ranking, ["Cruciferário", "Microfone", "Librífero"], date(2026, 1, 18)
        )
        # Librífero (complexa) pega o Intermediário/Experiente que menos serviu: Bia (1).
        self.assertEqual(sugestao["Librífero"], [2])
        usados = [cid for ids in sugestao.values() for cid in ids]
        self.assertEqual(len(usados), len(set(usados)))
        # Função simples restante prioriza quem menos serviu entre os restantes: Caio (3) e depois Ana (5).
        self.assertEqual(sugestao["Cruciferário"], [3])
        self.assertEqual(sugestao["Microfone"], [1])

    def test_nao_usa_coroinha_indisponivel_nem_inativo(self) -> None:
        coroinhas = [
            coroinha(1, "Ana", nivel="Experiente", indisponivel=date(2026, 1, 18)),
            coroinha(2, "Bia", nivel="Intermediário", restricao="Apenas Sábados"),
            coroinha(3, "Caio", nivel="Iniciante", ativo=0),  # sábado é 17/01
            coroinha(4, "Duda", nivel="Intermediário", restricao="Apenas Domingos"),
        ]
        sugestao = ei.sugerir_escala(
            coroinhas, {1: 0, 2: 0, 3: 0, 4: 2}, ["Cruciferário", "Librífero"], date(2026, 1, 18)
        )
        # Só Duda está disponível no domingo: fica reservada para a função complexa.
        self.assertEqual(sugestao, {"Cruciferário": [], "Librífero": [4]})
        # No sábado, Bia fica disponível e Duda não: Bia também fica no Librífero.
        sugestao_sabado = ei.sugerir_escala(
            coroinhas, {1: 0, 2: 0, 3: 0, 4: 2}, ["Cruciferário", "Librífero"], date(2026, 1, 17)
        )
        self.assertEqual(sugestao_sabado, {"Cruciferário": [], "Librífero": [2]})

    def test_funcoes_complexas_nunca_recebem_iniciante(self) -> None:
        coroinhas = [
            coroinha(1, "Ana", nivel="Iniciante"),
            coroinha(2, "Bia", nivel="Iniciante"),
            coroinha(3, "Caio", nivel="Intermediário"),
            coroinha(4, "Duda", nivel="Experiente"),
        ]
        ranking = {1: 0, 2: 1, 3: 4, 4: 6}
        funcoes = ["Librífero", "Turiferário", "Cerimoniário", "Cruciferário"]
        sugestao = ei.sugerir_escala(coroinhas, ranking, funcoes, date(2026, 1, 18))
        # Só há 2 qualificados para 3 funções complexas: nenhuma complexa recebe
        # Iniciante; a terceira fica sem sugestão e a simples usa a Iniciante.
        self.assertEqual(sugestao["Librífero"], [3])
        self.assertEqual(sugestao["Turiferário"], [4])
        self.assertEqual(sugestao["Cerimoniário"], [])
        self.assertEqual(sugestao["Cruciferário"], [1])  # Iniciante que menos serviu
        usados = [cid for ids in sugestao.values() for cid in ids]
        self.assertEqual(len(usados), len(set(usados)))

    def test_quinze_funcoes_solene_com_poucos_coroinhas(self) -> None:
        coroinhas = [
            coroinha(1, "Ana", nivel="Iniciante"),
            coroinha(2, "Bia", nivel="Intermediário"),
            coroinha(3, "Caio", nivel="Experiente"),
        ]
        ranking = {1: 0, 2: 2, 3: 1}
        sugestao = ei.sugerir_escala(
            coroinhas, ranking, self.FUNCOES_SOLENE, date(2026, 1, 18)
        )
        self.assertEqual(len(sugestao), 15)
        # 3 pessoas: cada uma é escalada uma única vez, em 3 funções preenchidas.
        preenchidas = {
            f: ids for f, ids in sugestao.items() if ids
        }
        ids_usados = [cid for ids in preenchidas.values() for cid in ids]
        self.assertEqual(len(ids_usados), 3)
        self.assertEqual(len(set(ids_usados)), 3)
        # Como só há 2 qualificados, apenas 2 complexas são preenchidas e nunca por Iniciante.
        complexas_preenchidas = {
            f: ids for f, ids in preenchidas.items() if f in ei.FUNCOES_COMPLEXAS
        }
        self.assertEqual(len(complexas_preenchidas), 2)
        self.assertTrue(
            all(cid in (2, 3) for ids in complexas_preenchidas.values() for cid in ids)
        )
        # O Iniciante disponível é colocado na primeira função prioritária (Ceruferários).
        self.assertEqual(preenchidas["Ceruferários (Entrada / Evangelho)"], [1])
        self.assertNotIn("Procissão", preenchidas)

    def test_iniciantes_priorizados_nas_velas_e_ofertorio_mesmo_com_historico_alto(
        self,
    ) -> None:
        coroinhas = [
            coroinha(1, "Ana", nivel="Iniciante"),
            coroinha(2, "Bia", nivel="Iniciante"),
            *[
                coroinha(i, f"Coroinha {i:02d}", nivel="Intermediário")
                for i in range(3, 13)
            ],
        ]
        ranking = {1: 50, 2: 60, **{i: 0 for i in range(3, 13)}}
        sugestao = ei.sugerir_escala(
            coroinhas,
            ranking,
            self.FUNCOES_COMUM,
            date(2026, 1, 18),
        )
        velas = set(sugestao["Ceruferários (Entrada / Evangelho)"])
        ofertorio = set(sugestao["Ofertório"])
        self.assertTrue({1, 2}.issubset(velas))
        self.assertNotIn(1, ofertorio)
        self.assertNotIn(2, ofertorio)
        for funcao, ids in sugestao.items():
            if funcao in ("Ceruferários (Entrada / Evangelho)", "Ofertório"):
                continue
            self.assertNotIn(1, ids, funcao)
            self.assertNotIn(2, ids, funcao)
        self.assertEqual(len(velas), 4)
        self.assertEqual(len(ofertorio), 3)

    def test_iniciantes_excedentes_completam_funcoes_simples_sem_complexas(
        self,
    ) -> None:
        coroinhas = [
            *[
                coroinha(i, f"Iniciante {i:02d}", nivel="Iniciante")
                for i in range(1, 11)
            ],
            *[
                coroinha(i, f"Experiente {i:02d}", nivel="Experiente")
                for i in range(11, 15)
            ],
        ]
        ranking = {i: 0 for i in range(1, 15)}
        sugestao = ei.sugerir_escala(
            coroinhas,
            ranking,
            self.FUNCOES_COMUM,
            date(2026, 1, 18),
        )
        iniciantes = set(range(1, 11))
        velas = set(sugestao["Ceruferários (Entrada / Evangelho)"])
        ofertorio = set(sugestao["Ofertório"])
        self.assertEqual(len(velas), 4)
        self.assertEqual(len(ofertorio), 3)
        self.assertTrue(velas.issubset(iniciantes))
        self.assertTrue(ofertorio.issubset(iniciantes))
        self.assertEqual(len((velas | ofertorio) & iniciantes), 7)
        # Os 3 Iniciantes restantes vão para funções simples, nunca complexas.
        for funcao in ei.FUNCOES_COMPLEXAS:
            if funcao not in sugestao:
                continue
            self.assertTrue(
                set(sugestao[funcao]).isdisjoint(iniciantes), funcao
            )
        ids_usados = {cid for ids in sugestao.values() for cid in ids}
        self.assertEqual(ids_usados, set(range(1, 15)))

    def test_todas_as_quinze_funcoes_com_coroinhas_suficientes(self) -> None:
        coroinhas = [
            coroinha(1, "Ana", nivel="Iniciante"),
            coroinha(2, "Bia", nivel="Iniciante"),
            coroinha(3, "Caio", nivel="Intermediário"),
            coroinha(4, "Duda", nivel="Experiente"),
            coroinha(5, "Eva", nivel="Intermediário"),
        ]
        # Só 5 pessoas para 15 funções -> 5 preenchidas, sem repetição.
        ranking = {i: i for i in range(1, 6)}
        sugestao = ei.sugerir_escala(
            coroinhas, ranking, self.FUNCOES_SOLENE, date(2026, 1, 18)
        )
        preenchidas = [cid for ids in sugestao.values() for cid in ids]
        self.assertEqual(len(preenchidas), 5)
        self.assertEqual(len(set(preenchidas)), 5)
        for funcao in ("Librífero", "Turiferário", "Cerimoniário"):
            self.assertEqual(len(sugestao[funcao]), 1, funcao)
            self.assertIn(sugestao[funcao][0], (3, 4, 5), funcao)

    def test_velas_recebe_quatro_e_ofertorio_tres(self) -> None:
        coroinhas = [
            coroinha(i, f"Coroinha {i:02d}", nivel="Intermediário")
            for i in range(1, 15)
        ]
        ranking = {i: i for i in range(1, 15)}
        sugestao = ei.sugerir_escala(
            coroinhas, ranking, self.FUNCOES_COMUM, date(2026, 1, 18)
        )
        self.assertEqual(len(sugestao["Ceruferários (Entrada / Evangelho)"]), 4)
        self.assertEqual(len(sugestao["Ofertório"]), 3)
        for funcao in self.FUNCOES_COMUM:
            if funcao not in ("Ceruferários (Entrada / Evangelho)", "Ofertório"):
                self.assertEqual(len(sugestao[funcao]), 1, funcao)
        ids_usados = [cid for ids in sugestao.values() for cid in ids]
        self.assertEqual(len(ids_usados), 14)
        self.assertEqual(len(set(ids_usados)), 14)
        self.assertEqual(ei.vagas_para_funcao("Ceruferários (Entrada / Evangelho)"), 4)
        self.assertEqual(ei.vagas_para_funcao("Ofertório"), 3)
        self.assertEqual(ei.vagas_para_funcao("Cruciferário"), 1)

    def test_velas_e_ofertorio_respeitam_limite_quando_faltam_pessoas(self) -> None:
        coroinhas = [coroinha(i, f"Coroinha {i:02d}") for i in range(1, 9)]
        sugestao = ei.sugerir_escala(
            coroinhas, {}, self.FUNCOES_COMUM, date(2026, 1, 18)
        )
        ids_usados = [cid for ids in sugestao.values() for cid in ids]
        self.assertEqual(len(ids_usados), 8)
        self.assertEqual(len(set(ids_usados)), 8)
        self.assertLessEqual(len(sugestao["Ceruferários (Entrada / Evangelho)"]), 4)
        self.assertLessEqual(len(sugestao["Ofertório"]), 3)

    def test_vinte_coroinhas_preenchem_todas_as_funcoes_com_vagas(self) -> None:
        coroinhas = [
            coroinha(i, f"Coroinha {i:02d}", nivel="Experiente" if i % 2 else "Iniciante")
            for i in range(1, 21)
        ]
        ranking = {i: i for i in range(1, 21)}
        sugestao = ei.sugerir_escala(
            coroinhas, ranking, self.FUNCOES_SOLENE, date(2026, 1, 18)
        )
        self.assertTrue(all(sugestao[funcao] for funcao in self.FUNCOES_SOLENE))
        ids_usados = [cid for ids in sugestao.values() for cid in ids]
        self.assertEqual(len(ids_usados), 20)
        self.assertEqual(len(set(ids_usados)), 20)
        self.assertEqual(len(sugestao["Ceruferários (Entrada / Evangelho)"]), 4)
        self.assertEqual(len(sugestao["Ofertório"]), 3)
        for funcao in ("Librífero", "Turiferário", "Cerimoniário"):
            for cid in sugestao[funcao]:
                self.assertEqual(cid % 2, 1, f"{funcao} recebeu Iniciante")

    def test_cerimoniario_tem_prioridade_maxima_nas_funcoes_de_lideranca(
        self,
    ) -> None:
        self.assertTrue(ei.eh_cargo_cerimoniario({"cargo": "Cerimoniário(a)"}))
        self.assertFalse(ei.eh_cargo_cerimoniario({"cargo": "Coroinha"}))
        self.assertTrue(ei.eh_funcao_lideranca("Cerimoniário"))
        self.assertTrue(ei.eh_funcao_lideranca("Missal"))
        self.assertTrue(ei.eh_funcao_lideranca("Turíbulo"))
        self.assertTrue(ei.eh_funcao_lideranca("Portador da comunhão"))
        self.assertFalse(ei.eh_funcao_lideranca("Cruciferário"))

        coroinhas = [
            coroinha(1, "Clara", nivel="Iniciante", cargo="Cerimoniário(a)"),
            coroinha(2, "Bia", nivel="Experiente"),
            coroinha(3, "Caio", nivel="Experiente"),
        ]
        ranking = {1: 100, 2: 0, 3: 0}
        for funcao in ("Cerimoniário", "Missal", "Turíbulo", "Portador da comunhão"):
            sugestao = ei.sugerir_escala(
                coroinhas, ranking, [funcao], date(2026, 1, 18)
            )
            self.assertEqual(sugestao[funcao], [1], funcao)
        # Sem função de liderança, o Cerimoniário(a) participa normalmente e
        # segue o rodízio justo como qualquer coroinha.
        sugestao_simples = ei.sugerir_escala(
            coroinhas, {1: 0, 2: 5, 3: 5}, ["Cruciferário"], date(2026, 1, 18)
        )
        self.assertEqual(sugestao_simples["Cruciferário"], [1])

    def test_cerimoniario_atua_como_mentor_na_missa_solene(self) -> None:
        self.assertTrue(ei.eh_funcao_solene("Cerimoniário"))
        self.assertTrue(ei.eh_funcao_solene("Turiferário"))
        self.assertFalse(ei.eh_funcao_solene("Librífero"))
        coroinhas = [
            coroinha(1, "Clara", nivel="Iniciante", cargo="Cerimoniário(a)"),
            *[
                coroinha(i, f"Coroinha {i:02d}", nivel="Intermediário")
                for i in range(2, 20)
            ],
        ]
        ranking = {1: 100, **{i: 0 for i in range(2, 20)}}
        sugestao = ei.sugerir_escala(
            coroinhas, ranking, self.FUNCOES_SOLENE, date(2026, 1, 18)
        )
        # Mesmo Iniciante e com histórico alto, a Clara assume "Cerimoniário"
        # (mentora da Missa Solene) em vez de ser gasta nas funções simples.
        self.assertEqual(sugestao["Cerimoniário"], [1])


if __name__ == "__main__":
    unittest.main(verbosity=2)
