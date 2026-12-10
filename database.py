"""Camada de persistência SQLite do Maggie - Gestão Pet Clinic (MVP).

Autor:
    Marinaldo Laranjeira de Souza (https://github.com/marinaldols)
"""

from __future__ import annotations

from pathlib import Path
import sqlite3
from typing import Any

from utils import gerar_hash_senha, normalizar_texto, verificar_senha


class BancoDados:
    """Gerencia a conexão SQLite, o esquema relacional e a autenticação.

    Attributes:
        conn: Conexão ativa com o banco de dados SQLite, configurada com
            ``sqlite3.Row``, ``PRAGMA foreign_keys = ON`` e função SQL
            ``NORMALIZAR``.
    """

    def __init__(self, caminho_db: Path | str) -> None:
        """Inicializa a conexão, cria as tabelas e semeia usuários padrão.

        Args:
            caminho_db: Caminho completo para o arquivo ``.db`` (ou ``":memory:"``).
        """
        self.conn = sqlite3.connect(caminho_db)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON;")
        self.conn.create_function("NORMALIZAR", 1, normalizar_texto)
        self.criar_tabelas()
        self.semear_usuarios_padrao()

    def criar_tabelas(self) -> None:
        """Cria o esquema relacional (DDL) caso as tabelas ainda não existam."""
        with self.conn:
            self.conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS usuarios (
                    usuario TEXT PRIMARY KEY,
                    perfil TEXT NOT NULL,
                    salt TEXT NOT NULL,
                    senha_hash TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS tutor (
                    cpf TEXT PRIMARY KEY,
                    nome TEXT NOT NULL,
                    celular TEXT,
                    email TEXT,
                    cep TEXT,
                    endereco TEXT,
                    bairro TEXT,
                    cidade TEXT,
                    uf TEXT,
                    usuario_registro TEXT
                );
                CREATE TABLE IF NOT EXISTS pet (
                    codigo TEXT PRIMARY KEY,
                    cpf_tutor TEXT NOT NULL,
                    nome TEXT NOT NULL,
                    tipo TEXT,
                    raca TEXT,
                    porte TEXT,
                    dt_nasc TEXT,
                    sexo TEXT,
                    cor TEXT,
                    usuario_registro TEXT,
                    FOREIGN KEY (cpf_tutor) REFERENCES tutor(cpf)
                );
                CREATE TABLE IF NOT EXISTS cuidados (
                    codigo_pet TEXT PRIMARY KEY,
                    alimentacao TEXT,
                    horarios TEXT,
                    alergias TEXT,
                    usuario_registro TEXT,
                    FOREIGN KEY (codigo_pet) REFERENCES pet(codigo) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS vacinas (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    codigo_pet TEXT NOT NULL,
                    vacina TEXT NOT NULL,
                    protege TEXT,
                    duracao TEXT,
                    proxima_dose TEXT,
                    usuario_registro TEXT,
                    FOREIGN KEY (codigo_pet) REFERENCES pet(codigo) ON DELETE CASCADE
                );
                """
            )

    def semear_usuarios_padrao(self) -> None:
        """Popula os perfis iniciais (``ADM`` e ``OPER``) na primeira execução."""
        if self.conn.execute("SELECT 1 FROM usuarios LIMIT 1").fetchone():
            return
        padroes = [("ADM", "ADM", "147"), ("OPER", "OPER", "123")]
        with self.conn:
            for usuario, perfil, senha in padroes:
                salt, senha_hash = gerar_hash_senha(senha)
                self.conn.execute(
                    "INSERT INTO usuarios (usuario, perfil, salt, senha_hash) VALUES (?, ?, ?, ?)",
                    (usuario, perfil, salt, senha_hash),
                )

    def autenticar(self, usuario: str, senha: str) -> str | None:
        """Autentica um usuário verificando seu hash armazenado.

        Args:
            usuario: Nome de usuário normalizado em maiúsculas.
            senha: Senha informada na tela de login.

        Returns:
            Nome do perfil (``"ADM"`` ou ``"OPER"``) se autenticado; ``None``
            se inválido.
        """
        row = self.conn.execute(
            "SELECT perfil, salt, senha_hash FROM usuarios WHERE usuario = ?",
            (usuario,),
        ).fetchone()
        if row and verificar_senha(senha, row["salt"], row["senha_hash"]):
            return str(row["perfil"])
        return None

    def executar(self, query: str, params: tuple[Any, ...] = ()) -> sqlite3.Cursor:
        """Executa uma instrução SQL parametrizada dentro de uma transação.

        Args:
            query: Comando SQL com placeholders ``?``.
            params: Tupla de parâmetros vinculados à consulta.

        Returns:
            Cursor SQLite resultante da execução.
        """
        with self.conn:
            return self.conn.execute(query, params)

    def buscar_pet_duplicado(
        self,
        cpf_tutor: str,
        nome: str,
        dt_nasc: str,
        ignorar_codigo: str | None = None,
    ) -> sqlite3.Row | None:
        """Verifica se o tutor já possui pet com mesmo nome normalizado e data.

        Regra de negócio: um mesmo tutor pode registrar pets com o mesmo nome
        apenas quando possuírem datas de nascimento distintas. A comparação de
        nome usa ``NORMALIZAR()`` (ignora acentos, espaços externos e caixa).

        Args:
            cpf_tutor: CPF formatado do tutor.
            nome: Nome do pet a validar.
            dt_nasc: Data de nascimento no formato ``DD/MM/AAAA``.
            ignorar_codigo: Código de pet a excluir da busca (usado no modo de
                edição para evitar falso positivo com o próprio registro).

        Returns:
            Registro ``sqlite3.Row`` contendo o ``codigo`` do pet conflitante,
            ou ``None`` se não houver duplicidade.
        """
        if ignorar_codigo:
            return self.executar(
                """
                SELECT codigo FROM pet
                WHERE cpf_tutor = ? AND NORMALIZAR(nome) = NORMALIZAR(?)
                  AND dt_nasc = ? AND codigo != ?
                """,
                (cpf_tutor, nome, dt_nasc, ignorar_codigo),
            ).fetchone()
        return self.executar(
            """
            SELECT codigo FROM pet
            WHERE cpf_tutor = ? AND NORMALIZAR(nome) = NORMALIZAR(?) AND dt_nasc = ?
            """,
            (cpf_tutor, nome, dt_nasc),
        ).fetchone()

    def excluir_pet_cascata(self, codigo_pet: str) -> None:
        """Remove um pet e todos os seus registros dependentes atomicamente.

        Args:
            codigo_pet: Código identificador do pet (ex.: ``"ABC-123"``).
        """
        with self.conn:
            self.conn.execute("DELETE FROM vacinas WHERE codigo_pet = ?", (codigo_pet,))
            self.conn.execute(
                "DELETE FROM cuidados WHERE codigo_pet = ?", (codigo_pet,)
            )
            self.conn.execute("DELETE FROM pet WHERE codigo = ?", (codigo_pet,))

    def fechar(self) -> None:
        """Encerra a conexão ativa com o banco de dados."""
        self.conn.close()
