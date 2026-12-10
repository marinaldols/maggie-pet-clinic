"""Testes unitários do Maggie - Gestão Pet Clinic (MVP).

Cobre normalização Unicode, máscaras de entrada, segurança de senhas e
regras de negócio do banco SQLite (incluindo duplicidade de pets).
"""

from __future__ import annotations

import unittest

from database import BancoDados
from utils import (
    aplicar_mascara,
    gerar_hash_senha,
    normalizar_texto,
    verificar_senha,
)


class TestNormalizarTexto(unittest.TestCase):
    """Testes da função normalizar_texto."""

    def test_remove_acentos_espacos_e_caixa(self) -> None:
        self.assertEqual(normalizar_texto("  Tóbi  "), "tobi")
        self.assertEqual(normalizar_texto("TOBI"), "tobi")
        self.assertEqual(normalizar_texto("tÓbÍ"), "tobi")
        self.assertEqual(normalizar_texto("Coração ÁGUA"), "coracao agua")

    def test_none_e_vazio(self) -> None:
        self.assertEqual(normalizar_texto(None), "")
        self.assertEqual(normalizar_texto(""), "")
        self.assertEqual(normalizar_texto("   "), "")


class TestAplicarMascara(unittest.TestCase):
    """Testes da função aplicar_mascara."""

    def test_mascara_cpf(self) -> None:
        self.assertEqual(
            aplicar_mascara("12345678901", "###.###.###-##"), "123.456.789-01"
        )
        self.assertEqual(
            aplicar_mascara("123.456.789-01999", "###.###.###-##"), "123.456.789-01"
        )
        self.assertEqual(aplicar_mascara("12345", "###.###.###-##"), "123.45")

    def test_mascara_data_cep_e_celular(self) -> None:
        self.assertEqual(aplicar_mascara("05042021", "##/##/####"), "05/04/2021")
        self.assertEqual(aplicar_mascara("37500000", "##.###-###"), "37.500-000")
        self.assertEqual(
            aplicar_mascara("35999887766", "(##) # ####-####"), "(35) 9 9988-7766"
        )

    def test_mascara_ignora_caracteres_invalidos(self) -> None:
        self.assertEqual(aplicar_mascara("12a34b56c", "##/##/####"), "12/34/56")

    def test_mascara_codigo_pet_alfanumerico(self) -> None:
        self.assertEqual(
            aplicar_mascara("ab12cd", "###-###", alfanumerico=True), "AB1-2CD"
        )
        self.assertEqual(
            aplicar_mascara("abc-123-xyz", "###-###", alfanumerico=True), "ABC-123"
        )


class TestSegurancaSenhas(unittest.TestCase):
    """Testes de derivação e verificação de senhas PBKDF2."""

    def test_hash_e_verificacao(self) -> None:
        salt, senha_hash = gerar_hash_senha("segredo123")
        self.assertTrue(verificar_senha("segredo123", salt, senha_hash))
        self.assertFalse(verificar_senha("errada", salt, senha_hash))

    def test_salts_aleatorios_diferentes(self) -> None:
        salt1, hash1 = gerar_hash_senha("mesma_senha")
        salt2, hash2 = gerar_hash_senha("mesma_senha")
        self.assertNotEqual(salt1, salt2)
        self.assertNotEqual(hash1, hash2)


class TestRegrasBancoDados(unittest.TestCase):
    """Testes da camada SQLite, autenticação e regra de duplicidade de pets."""

    def setUp(self) -> None:
        self.db = BancoDados(":memory:")
        self.db.executar(
            "INSERT INTO tutor (cpf, nome, usuario_registro) VALUES (?, ?, ?)",
            ("111.222.333-44", "Ana Silva", "ADM"),
        )
        self.db.executar(
            "INSERT INTO tutor (cpf, nome, usuario_registro) VALUES (?, ?, ?)",
            ("555.666.777-88", "Carlos Lima", "ADM"),
        )
        self.db.executar(
            """
            INSERT INTO pet (codigo, cpf_tutor, nome, tipo, raca, porte, dt_nasc, sexo, cor, usuario_registro)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "ABC-123",
                "111.222.333-44",
                "Tóbi",
                "Cão",
                "SRD",
                "Médio",
                "10/05/2020",
                "M",
                "Caramelo",
                "ADM",
            ),
        )

    def tearDown(self) -> None:
        self.db.fechar()

    def test_autenticacao_perfis_padrao(self) -> None:
        self.assertEqual(self.db.autenticar("ADM", "147"), "ADM")
        self.assertEqual(self.db.autenticar("OPER", "123"), "OPER")
        self.assertIsNone(self.db.autenticar("ADM", "senha_errada"))
        self.assertIsNone(self.db.autenticar("INEXISTENTE", "123"))

    def test_duplicidade_mesmo_tutor_nome_normalizado_e_mesma_data(self) -> None:
        duplicado = self.db.buscar_pet_duplicado(
            "111.222.333-44", "  tobi  ", "10/05/2020"
        )
        self.assertIsNotNone(duplicado)
        assert duplicado is not None
        self.assertEqual(duplicado["codigo"], "ABC-123")

    def test_permite_mesmo_nome_com_data_nascimento_diferente(self) -> None:
        duplicado = self.db.buscar_pet_duplicado(
            "111.222.333-44", "Tóbi", "11/05/2020"
        )
        self.assertIsNone(duplicado)

    def test_permite_mesmo_nome_e_data_para_outro_tutor(self) -> None:
        duplicado = self.db.buscar_pet_duplicado(
            "555.666.777-88", "Tóbi", "10/05/2020"
        )
        self.assertIsNone(duplicado)

    def test_modo_edicao_ignora_proprio_codigo(self) -> None:
        duplicado = self.db.buscar_pet_duplicado(
            "111.222.333-44", "TOBI", "10/05/2020", ignorar_codigo="ABC-123"
        )
        self.assertIsNone(duplicado)

    def test_excluir_pet_cascata_remove_cuidados_e_vacinas(self) -> None:
        self.db.executar(
            "INSERT INTO cuidados VALUES (?, ?, ?, ?, ?)",
            ("ABC-123", "Ração", "08h e 18h", "Nenhuma", "ADM"),
        )
        self.db.executar(
            "INSERT INTO vacinas (codigo_pet, vacina, usuario_registro) VALUES (?, ?, ?)",
            ("ABC-123", "V10", "ADM"),
        )
        self.db.excluir_pet_cascata("ABC-123")

        self.assertIsNone(
            self.db.executar("SELECT 1 FROM pet WHERE codigo = ?", ("ABC-123",)).fetchone()
        )
        self.assertIsNone(
            self.db.executar(
                "SELECT 1 FROM cuidados WHERE codigo_pet = ?", ("ABC-123",)
            ).fetchone()
        )
        self.assertIsNone(
            self.db.executar(
                "SELECT 1 FROM vacinas WHERE codigo_pet = ?", ("ABC-123",)
            ).fetchone()
        )


if __name__ == "__main__":
    unittest.main()
