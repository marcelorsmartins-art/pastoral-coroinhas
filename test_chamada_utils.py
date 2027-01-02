# -*- coding: utf-8 -*-
"""Testes das funções puras da aba Chamada / Presença."""

from __future__ import annotations

import unittest
from datetime import date

import chamada_utils as cu


class TestResumosChamada(unittest.TestCase):
    def test_resumo_chamada_conta_status(self) -> None:
        participacoes = [
            {"status": "Presente"},
            {"status": "Faltou"},
            {"status": "Substituido"},
            {},
        ]
        self.assertEqual(
            cu.resumo_chamada(participacoes),
            {"total": 4, "presentes": 2, "faltas": 1, "substituicoes": 1},
        )
        self.assertEqual(
            cu.resumo_chamada([]),
            {"total": 0, "presentes": 0, "faltas": 0, "substituicoes": 0},
        )

    def test_resumo_escala_usa_contagens_ou_total(self) -> None:
        escala = {
            "total_participacoes": 5,
            "total_presentes": 3,
            "total_faltas": 1,
            "total_substituicoes": 1,
            "chamada_realizada": 1,
        }
        self.assertEqual(
            cu.resumo_escala(escala),
            {
                "total": 5,
                "presentes": 3,
                "faltas": 1,
                "substituicoes": 1,
                "chamada_realizada": True,
            },
        )
        escala_sem_total = {
            "total_presentes": 2,
            "total_faltas": 1,
            "total_substituicoes": 0,
            "chamada_realizada": 0,
        }
        self.assertEqual(cu.resumo_escala(escala_sem_total)["total"], 3)
        self.assertFalse(cu.chamada_realizada(escala_sem_total))
        self.assertFalse(cu.chamada_realizada({}))
        self.assertTrue(cu.chamada_realizada({"chamada_realizada": True}))

    def test_listar_capelas_deduplica_e_ordena(self) -> None:
        escalas = [
            {"capela": "Capela São José"},
            {"capela": "  capela sao jose  "},
            {"capela": "Matriz"},
            {"capela": ""},
            {},
            {"capela": "matriz"},
        ]
        self.assertEqual(
            cu.listar_capelas_escalas(escalas),
            ["Capela São José", "Matriz"],
        )

    def test_filtrar_escalas_por_capela_periodo_e_pendentes(self) -> None:
        escalas = [
            {
                "id": 1,
                "data_missa": "2026-01-04",
                "capela": "Matriz",
                "chamada_realizada": 0,
            },
            {
                "id": 2,
                "data_missa": "2026-01-11",
                "capela": "Capela São José",
                "chamada_realizada": 1,
            },
            {
                "id": 3,
                "data_missa": "2026-02-01",
                "capela": "matriz",
                "chamada_realizada": 0,
            },
        ]
        self.assertEqual(
            [e["id"] for e in cu.filtrar_escalas(escalas)],
            [1, 2, 3],
        )
        self.assertEqual(
            [e["id"] for e in cu.filtrar_escalas(escalas, capela="MATRIZ")],
            [1, 3],
        )
        self.assertEqual(
            [
                e["id"]
                for e in cu.filtrar_escalas(escalas, capela="Todas as capelas")
            ],
            [1, 2, 3],
        )
        self.assertEqual(
            [
                e["id"]
                for e in cu.filtrar_escalas(
                    escalas,
                    data_inicio=date(2026, 1, 4),
                    data_fim="2026-01-31",
                )
            ],
            [1, 2],
        )
        self.assertEqual(
            [e["id"] for e in cu.filtrar_escalas(escalas, somente_pendentes=True)],
            [1, 3],
        )
        self.assertEqual(
            [
                e["id"]
                for e in cu.filtrar_escalas(
                    escalas, capela="Matriz", somente_pendentes=True
                )
            ],
            [1, 3],
        )
        with self.assertRaises(ValueError):
            cu.filtrar_escalas(
                escalas, data_inicio="2026-02-01", data_fim="2026-01-01"
            )

    def test_coroinhas_disponiveis_substituicao(self) -> None:
        coroinhas = [
            {"id": 1, "nome": "Ana", "ativo": 1},
            {"id": 2, "nome": "Bruno", "ativo": 1},
            {"id": 3, "nome": "Carla", "ativo": 0},
            {"id": 4, "nome": "Diego", "ativo": 1},
        ]
        participacoes = [
            {"coroinha_id": 1, "funcao": "Cruz"},
            {"coroinha_id": 2, "funcao": "Missal"},
        ]
        disponiveis = cu.coroinhas_disponiveis_substituicao(
            coroinhas, participacoes, coroinha_atual_id=1
        )
        self.assertEqual([c["id"] for c in disponiveis], [4])

    def test_texto_substituicao(self) -> None:
        self.assertEqual(
            cu.texto_substituicao(
                {"nome": "Diego", "substituto_de_nome": "Ana"}
            ),
            "Diego substituiu Ana",
        )
        self.assertEqual(
            cu.texto_substituicao({"nome": "Diego", "substituto_de_nome": ""}),
            "Serviu como substituto",
        )
        self.assertEqual(cu.texto_substituicao({}), "Serviu como substituto")


class TestReunioes(unittest.TestCase):
    def _dados(self) -> tuple[list[dict], list[dict], list[dict]]:
        coroinhas = [
            {"id": 1, "nome": "Ana Clara", "ativo": 1},
            {"id": 2, "nome": "Bruno Souza", "ativo": 1},
            {"id": 3, "nome": "Carla Dias", "ativo": 0},
        ]
        reunioes = [
            {"id": 10, "data_reuniao": "2026-03-01", "tema": "Formação Mensal", "observacoes": "Liturgia"},
            {"id": 11, "data_reuniao": "2026-03-08", "tema": "Ensaio São Sebastião", "observacoes": None},
            {"id": 12, "data_reuniao": "2026-04-05", "tema": "Formação", "observacoes": "Canto"},
        ]
        presencas = [
            {"reuniao_id": 10, "coroinha_id": 1, "presente": 1, "nome": "Ana Clara"},
            {"reuniao_id": 10, "coroinha_id": 1, "presente": 1, "nome": "Ana Clara"},
            {"reuniao_id": 10, "coroinha_id": 3, "presente": 1, "nome": "Carla Dias"},
            {"reuniao_id": 10, "coroinha_id": 2, "presente": 0, "nome": "Bruno Souza"},
            {"reuniao_id": 11, "coroinha_id": 1, "presente": 1, "nome": "Ana Clara"},
            {"reuniao_id": 11, "coroinha_id": 2, "presente": 1, "nome": "Bruno Souza"},
            {"reuniao_id": 99, "coroinha_id": 1, "presente": 1, "nome": "Ana Clara"},
        ]
        return coroinhas, reunioes, presencas

    def test_ids_presentes_reuniao(self) -> None:
        _coroinhas, _reunioes, presencas = self._dados()
        self.assertEqual(cu.ids_presentes_reuniao(presencas, 10), [1, 3])
        self.assertEqual(cu.ids_presentes_reuniao(presencas, 11), [1, 2])
        self.assertEqual(cu.ids_presentes_reuniao(presencas, 999), [])
        self.assertEqual(cu.ids_presentes_reuniao(presencas, "10"), [1, 3])

    def test_resumo_reuniao_presentes_ausentes_e_percentual(self) -> None:
        coroinhas, _reunioes, presencas = self._dados()
        resumo = cu.resumo_reuniao(10, presencas, coroinhas)
        self.assertEqual(
            [p["nome"] for p in resumo["presentes"]],
            ["Ana Clara", "Carla Dias"],
        )
        self.assertFalse(resumo["presentes"][1]["ativo"])
        self.assertEqual([a["nome"] for a in resumo["ausentes"]], ["Bruno Souza"])
        self.assertEqual(resumo["total_presentes"], 2)
        self.assertEqual(resumo["total_ausentes"], 1)
        self.assertEqual(resumo["total"], 3)
        self.assertEqual(resumo["percentual"], 66.7)

        resumo_11 = cu.resumo_reuniao(11, presencas, coroinhas)
        self.assertEqual(resumo_11["total_presentes"], 2)
        self.assertEqual(resumo_11["total_ausentes"], 0)
        self.assertEqual(resumo_11["percentual"], 100.0)

        resumo_vazio = cu.resumo_reuniao(12, [], coroinhas)
        self.assertEqual(resumo_vazio["total_presentes"], 0)
        self.assertEqual([a["nome"] for a in resumo_vazio["ausentes"]], ["Ana Clara", "Bruno Souza"])
        self.assertEqual(resumo_vazio["percentual"], 0.0)

    def test_filtrar_reunioes_busca_e_periodo(self) -> None:
        _coroinhas, reunioes, _presencas = self._dados()
        self.assertEqual([r["id"] for r in cu.filtrar_reunioes(reunioes)], [10, 11, 12])
        self.assertEqual(
            [r["id"] for r in cu.filtrar_reunioes(reunioes, busca="formacao")],
            [10, 12],
        )
        self.assertEqual(
            [r["id"] for r in cu.filtrar_reunioes(reunioes, busca="ensaio sao")],
            [11],
        )
        self.assertEqual(
            [r["id"] for r in cu.filtrar_reunioes(reunioes, busca="08/03/2026")],
            [11],
        )
        self.assertEqual(
            [
                r["id"]
                for r in cu.filtrar_reunioes(
                    reunioes, data_inicio="2026-03-01", data_fim="2026-03-31"
                )
            ],
            [10, 11],
        )
        self.assertEqual(
            [
                r["id"]
                for r in cu.filtrar_reunioes(
                    reunioes, busca="formacao", data_inicio="2026-04-01"
                )
            ],
            [12],
        )
        with self.assertRaises(ValueError):
            cu.filtrar_reunioes(
                reunioes, data_inicio="2026-04-01", data_fim="2026-03-01"
            )

    def test_filtrar_reunioes_data_malformada_nao_quebra_busca(self) -> None:
        reunioes = [
            {"id": 1, "data_reuniao": "2026-13-99", "tema": "Ensaio"},
            {"id": 2, "data_reuniao": "2026-03-08", "tema": "Formação"},
        ]
        self.assertEqual(
            [r["id"] for r in cu.filtrar_reunioes(reunioes, busca="13-99")],
            [1],
        )
        self.assertEqual(
            [r["id"] for r in cu.filtrar_reunioes(reunioes, busca="08/03/2026")],
            [2],
        )

    def test_filtrar_coroinhas_e_dividir_ativos(self) -> None:
        coroinhas, _reunioes, _presencas = self._dados()
        self.assertEqual(
            [c["id"] for c in cu.filtrar_coroinhas_busca(coroinhas, "souza")],
            [2],
        )
        self.assertEqual(
            [c["id"] for c in cu.filtrar_coroinhas_busca(coroinhas, "ana clara")],
            [1],
        )
        self.assertEqual(len(cu.filtrar_coroinhas_busca(coroinhas, "  ")), 3)
        self.assertEqual(cu.filtrar_coroinhas_busca(coroinhas, "inexistente"), [])

        ativos, inativos = cu.dividir_ativos_inativos(coroinhas)
        self.assertEqual([c["id"] for c in ativos], [1, 2])
        self.assertEqual([c["id"] for c in inativos], [3])

    def test_painel_frequencia_e_medalha(self) -> None:
        coroinhas, reunioes, presencas = self._dados()
        painel = cu.painel_frequencia_reunioes(coroinhas, reunioes, presencas)
        por_id = {item["coroinha_id"]: item for item in painel}
        self.assertEqual(por_id[1]["frequentou"], 2)  # reunião 99 ignorada
        self.assertEqual(por_id[1]["total_reunioes"], 3)
        self.assertEqual(por_id[1]["falta_para_medalha"], 1)
        self.assertFalse(por_id[1]["medalha_conquistada"])
        self.assertEqual(por_id[1]["percentual"], 66.7)
        self.assertEqual(por_id[2]["frequentou"], 1)
        self.assertEqual(por_id[2]["falta_para_medalha"], 2)
        self.assertEqual(por_id[3]["frequentou"], 1)
        self.assertFalse(por_id[3]["ativo"])
        # Ativos primeiro, depois por mais frequência e nome.
        self.assertEqual([item["coroinha_id"] for item in painel], [1, 2, 3])

        medalha = cu.painel_frequencia_reunioes(
            [{"id": 1, "nome": "Ana Clara", "ativo": 1}],
            [{"id": 1}, {"id": 2}, {"id": 3}],
            [
                {"reuniao_id": 1, "coroinha_id": 1, "presente": 1},
                {"reuniao_id": 2, "coroinha_id": 1, "presente": 1},
                {"reuniao_id": 3, "coroinha_id": 1, "presente": 1},
            ],
        )[0]
        self.assertTrue(medalha["medalha_conquistada"])
        self.assertEqual(medalha["falta_para_medalha"], 0)
        self.assertEqual(medalha["percentual"], 100.0)

        sem_reunioes = cu.painel_frequencia_reunioes(
            [{"id": 1, "nome": "Ana Clara", "ativo": 1}], [], []
        )[0]
        self.assertEqual(sem_reunioes["frequentou"], 0)
        self.assertEqual(sem_reunioes["percentual"], 0.0)
        self.assertEqual(sem_reunioes["falta_para_medalha"], 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
