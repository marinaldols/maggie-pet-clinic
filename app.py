"""Maggie - Gestão Pet Clinic (MVP).

Sistema desktop de CRM (Customer Relationship Management) e prontuário médico
voltado para a rotina administrativa de petshops e clínicas veterinárias.

Arquitetura e Recursos Principais:
    - Controle de Acesso Baseado em Perfis (RBAC): perfis ``ADM`` e ``OPER``.
    - Segurança de Credenciais: hash PBKDF2-HMAC-SHA256 com salt individual e
      verificação em tempo constante (``hmac.compare_digest``).
    - Persistência Local: SQLite com integridade referencial ativada
      (``PRAGMA foreign_keys = ON``), transações atômicas e função Unicode
      customizada (``NORMALIZAR``) para prevenção de duplicidade.
    - Relatórios Clínicos: visualização consolidada de todos os pets do tutor
      e exportação em PDF via ``fpdf2``.
    - Interface Gráfica: Tkinter/ttk em múltiplas abas, máscaras dinâmicas em
      tempo real, tema claro/escuro, internacionalização (PT-BR / EN-US) e
      aba de dedicatória com imagem.

Requisitos:
    - Python 3.12+
    - fpdf2 e pillow (``pip install fpdf2 pillow``)

Autor:
    Marinaldo Laranjeira de Souza (https://github.com/marinaldols)
"""

from __future__ import annotations

import datetime
import hmac
from pathlib import Path
import random
import sqlite3
import string
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Any

from fpdf import FPDF
from PIL import Image, ImageTk

from database import BancoDados
from utils import (
    AUTOR_EXIBICAO,
    TECLAS_NAVEGACAO,
    TEXTOS,
    UFS_BR,
    aplicar_mascara,
)


class AppPet:
    """Controlador principal da aplicação desktop Maggie - Gestão Pet Clinic.

    Gerencia o ciclo de vida da janela Tkinter, autenticação RBAC, fluxo de
    cadastro em abas, consultas, geração de relatórios PDF, tema e idioma.
    """

    def __init__(self, root: tk.Tk) -> None:
        """Configura a janela raiz, estado inicial e tela de login.

        Args:
            root: Instância principal ``tk.Tk`` da aplicação.
        """
        self.root = root
        self.root.title("Maggie - Gestão Pet Clinic")
        self.root.geometry("820x680")
        self.root.protocol("WM_DELETE_WINDOW", self.encerrar_aplicacao)

        self.idioma: str = "BR"
        self.tema_escuro: bool = False
        self.codigo_em_edicao: str | None = None
        self.usuario_logado: str | None = None
        self.relatorio_dados: dict[str, Any] | None = None
        self.db: BancoDados | None = None
        self._img_dedicatoria: ImageTk.PhotoImage | None = None

        self._i18n_widgets: list[tuple[Any, str]] = []
        self._i18n_trees: list[tuple[ttk.Treeview, tuple[tuple[str, str], ...]]] = []

        self.header_autoria = ttk.Label(
            self.root, text=AUTOR_EXIBICAO, font=("Arial", 8, "italic")
        )
        self.header_autoria.pack(side="top", anchor="e", padx=10, pady=2)

        self.frame_login = ttk.Frame(self.root)
        self.frame_sistema = ttk.Frame(self.root)

        self.arquivo_config = Path("maggie_config.txt")
        self.pasta_destino = self._carregar_pasta_config()

        self.construir_tela_login()
        self.aplicar_tema()

    # --------------------------------------------------------------------------
    # Helpers Internos
    # --------------------------------------------------------------------------

    def _t(self, chave: str) -> str:
        """Retorna a string traduzida correspondente à chave no idioma ativo."""
        return TEXTOS[self.idioma][chave]

    def _reg(self, widget: Any, chave: str) -> Any:
        """Registra um widget para atualização automática na troca de idioma."""
        self._i18n_widgets.append((widget, chave))
        return widget

    def _reg_tree(
        self, tree: ttk.Treeview, colunas_chaves: tuple[tuple[str, str], ...]
    ) -> ttk.Treeview:
        """Registra os cabeçalhos de um ``Treeview`` para troca de idioma."""
        self._i18n_trees.append((tree, colunas_chaves))
        return tree

    def _carregar_pasta_config(self) -> Path | None:
        """Lê o diretório de dados salvo em ``maggie_config.txt``, se válido."""
        if not self.arquivo_config.exists():
            return None
        caminho_salvo = Path(self.arquivo_config.read_text(encoding="utf-8").strip())
        return caminho_salvo if caminho_salvo.exists() else None

    def _definir_entry_readonly(self, entry: ttk.Entry, valor: str) -> None:
        """Atualiza o conteúdo de um ``ttk.Entry`` mantendo seu estado ``readonly``."""
        entry.config(state="normal")
        entry.delete(0, tk.END)
        entry.insert(0, valor)
        entry.config(state="readonly")

    def encerrar_aplicacao(self) -> None:
        """Fecha a conexão com o banco de dados e encerra a janela principal."""
        if self.db is not None:
            self.db.fechar()
            self.db = None
        self.root.destroy()

    # --------------------------------------------------------------------------
    # Módulo de Autenticação e Inicialização
    # --------------------------------------------------------------------------

    def construir_tela_login(self) -> None:
        """Constrói o formulário de login e vincula a tecla ``Enter``."""
        self.frame_login.pack(expand=True, fill="both")

        frame_centro = ttk.Frame(self.frame_login)
        frame_centro.place(relx=0.5, rely=0.5, anchor="center")

        ttk.Label(
            frame_centro, text="Acesso ao Sistema", font=("Arial", 16, "bold")
        ).pack(pady=15)

        if not self.pasta_destino:
            ttk.Label(
                frame_centro,
                text="PRIMEIRO ACESSO\nConfiguração restrita ao Administrador.",
                foreground="#d9534f",
                justify="center",
            ).pack(pady=10)

        ttk.Label(frame_centro, text="Usuário (ADM ou OPER):").pack(pady=5)
        self.ent_usuario = ttk.Entry(frame_centro, width=30)
        self.ent_usuario.pack(pady=5)
        self.ent_usuario.focus_set()

        ttk.Label(frame_centro, text="Senha:").pack(pady=5)
        self.ent_senha = ttk.Entry(frame_centro, width=30, show="*")
        self.ent_senha.pack(pady=5)

        ttk.Button(frame_centro, text="Entrar", command=self.validar_login).pack(
            pady=20
        )
        self.root.bind("<Return>", lambda _event: self.validar_login())

    def validar_login(self) -> None:
        """Valida as credenciais informadas via SQLite ou bootstrap inicial."""
        usuario = self.ent_usuario.get().strip().upper()
        senha = self.ent_senha.get().strip()

        if not self.pasta_destino:
            if hmac.compare_digest(usuario, "ADM") and hmac.compare_digest(
                senha, "147"
            ):
                self.configurar_primeiro_acesso()
            else:
                messagebox.showerror(
                    "Acesso Negado",
                    "O primeiro acesso para criação do banco de dados\ndeve ser feito pelo usuário ADM.",
                )
            return

        db_temp = BancoDados(self.pasta_destino / "pet_clinic.db")
        perfil = db_temp.autenticar(usuario, senha)
        if perfil:
            self.db = db_temp
            self.usuario_logado = perfil
            self.iniciar_sistema()
        else:
            db_temp.fechar()
            messagebox.showerror("Acesso Negado", "Usuário ou senha inválidos.")

    def configurar_primeiro_acesso(self) -> None:
        """Provisiona o diretório local, cria o banco e grava ``maggie_config.txt``."""
        pasta_base = filedialog.askdirectory(
            title="Selecione a pasta principal para salvar os dados"
        )
        if not pasta_base:
            messagebox.showwarning("Aviso", "Configuração cancelada.")
            return

        self.pasta_destino = Path(pasta_base) / "maggie_dados"
        self.pasta_destino.mkdir(parents=True, exist_ok=True)
        self.arquivo_config.write_text(str(self.pasta_destino), encoding="utf-8")

        self.db = BancoDados(self.pasta_destino / "pet_clinic.db")
        self.usuario_logado = "ADM"
        self.iniciar_sistema()

    def iniciar_sistema(self) -> None:
        """Monta a interface principal com controle de abas conforme o perfil RBAC."""
        self.root.unbind("<Return>")

        self.frame_login.pack_forget()
        self.frame_sistema.pack(expand=True, fill="both")

        self._i18n_widgets.clear()
        self._i18n_trees.clear()
        for widget in self.frame_sistema.winfo_children():
            widget.destroy()

        frame_topo = ttk.Frame(self.frame_sistema)
        frame_topo.pack(fill="x", padx=10, pady=5)
        self.lbl_usuario_logado = ttk.Label(
            frame_topo,
            text=f"{self._t('logged_as')}: {self.usuario_logado}",
            font=("Arial", 9, "bold"),
        )
        self.lbl_usuario_logado.pack(side="left")
        self.btn_logout = self._reg(
            ttk.Button(frame_topo, text=self._t("logout"), command=self.fazer_logout),
            "logout",
        )
        self.btn_logout.pack(side="right")

        self.notebook = ttk.Notebook(self.frame_sistema)
        self.notebook.pack(expand=True, fill="both", padx=10, pady=5)

        self.abas: dict[str, ttk.Frame] = {}
        for key in (
            "cadastro",
            "search",
            "report",
            "delete",
            "settings",
            "dedication",
        ):
            frame = ttk.Frame(self.notebook)
            self.abas[key] = frame
            self.notebook.add(frame, text=self._t(key))

        # RBAC: operadores não têm acesso à aba de manutenção/exclusão
        if self.usuario_logado == "OPER":
            self.notebook.hide(self.abas["delete"])

        barra_cadastro = ttk.Frame(self.abas["cadastro"])
        barra_cadastro.pack(fill="x", padx=5, pady=(5, 0))
        self.lbl_modo_cadastro = ttk.Label(
            barra_cadastro, text="", font=("Arial", 9, "bold")
        )
        self.lbl_modo_cadastro.pack(side="left", padx=5)
        self.btn_novo_cadastro = self._reg(
            ttk.Button(
                barra_cadastro, text=self._t("new_reg"), command=self.limpar_cadastro
            ),
            "new_reg",
        )
        self.btn_novo_cadastro.pack(side="right", padx=5)

        self.sub_notebook = ttk.Notebook(self.abas["cadastro"])
        self.sub_notebook.pack(expand=True, fill="both", padx=5, pady=5)

        self.sub_abas: dict[str, ttk.Frame] = {}
        for key in ("tutor", "pet", "care", "vax"):
            frame = ttk.Frame(self.sub_notebook)
            self.sub_abas[key] = frame
            self.sub_notebook.add(frame, text=self._t(key))

        self.construir_aba_tutor()
        self.construir_aba_pet()
        self.construir_aba_cuidados()
        self.construir_aba_vacinas()
        self.construir_aba_consulta()
        self.construir_aba_relatorio()
        self.construir_aba_exclusao()
        self.construir_aba_ajustes()
        self.construir_aba_dedicatoria()

        self.aplicar_tema()

    def limpar_cadastro(self, silencioso: bool = False) -> None:
        """Cancela o modo de edição e limpa todos os campos da aba Cadastro.

        Args:
            silencioso: Se ``True``, evita alterar o foco para o campo CPF.
        """
        self.codigo_em_edicao = None
        self.lbl_modo_cadastro.config(text="")

        for var in self.vars_tutor.values():
            var.set("")

        self._definir_entry_readonly(self.ent_pet_cpf, "")
        for entry in (
            self.ent_pet_nome,
            self.ent_pet_raca,
            self.ent_pet_nasc,
            self.ent_pet_cor,
        ):
            entry.delete(0, tk.END)
        for combo in (self.cb_pet_tipo, self.cb_pet_porte, self.cb_pet_sexo):
            combo.set("")
        self.lbl_idade.config(text=f"{self._t('idade_prefix')}: -")

        self._definir_entry_readonly(self.ent_care_cod, "")
        for entry in (self.ent_care_comida, self.ent_care_hora, self.ent_care_alergia):
            entry.delete(0, tk.END)

        self._definir_entry_readonly(self.ent_vax_cod, "")
        for entry in self.ent_vax_inputs.values():
            entry.delete(0, tk.END)
        self.tree_vax.delete(*self.tree_vax.get_children())

        self.sub_notebook.select(self.sub_abas["tutor"])
        if not silencioso:
            self.entries_tutor["cpf"].focus_set()

    def fazer_logout(self) -> None:
        """Encerra a sessão ativa, fecha o banco e retorna à tela de login."""
        if self.db is not None:
            self.db.fechar()
            self.db = None

        self.usuario_logado = None
        self.codigo_em_edicao = None
        self.relatorio_dados = None

        self.ent_usuario.delete(0, tk.END)
        self.ent_senha.delete(0, tk.END)

        self.frame_sistema.pack_forget()
        self.frame_login.pack(expand=True, fill="both")
        self.ent_usuario.focus_set()
        self.root.bind("<Return>", lambda _event: self.validar_login())

    # --------------------------------------------------------------------------
    # Módulo de Máscaras Dinâmicas
    # --------------------------------------------------------------------------

    def _vincular_mascara(
        self, event: tk.Event[Any], padrao: str, alfanumerico: bool = False
    ) -> None:
        """Aplica ``aplicar_mascara`` ao widget alvo durante eventos ``KeyRelease``."""
        if event.keysym in TECLAS_NAVEGACAO:
            return
        entry = event.widget
        texto = entry.get()
        formatado = aplicar_mascara(texto, padrao, alfanumerico=alfanumerico)
        if texto != formatado:
            entry.delete(0, tk.END)
            entry.insert(0, formatado)

    def formatar_campo_busca(
        self, event: tk.Event[Any], tipo_var: tk.StringVar
    ) -> None:
        """Alterna dinamicamente a máscara entre CPF e Código do Pet."""
        if tipo_var.get() == "CPF":
            self._vincular_mascara(event, "###.###.###-##")
        else:
            self._vincular_mascara(event, "###-###", alfanumerico=True)

    # --------------------------------------------------------------------------
    # Sub-aba 1: Tutor
    # --------------------------------------------------------------------------

    def construir_aba_tutor(self) -> None:
        """Constrói o formulário de cadastro e atualização de tutores."""
        f = self.sub_abas["tutor"]
        campos = [
            ("lbl_cpf", "cpf", "###.###.###-##"),
            ("lbl_nome", "nome", None),
            ("lbl_celular", "celular", "(##) # ####-####"),
            ("lbl_email", "email", None),
            ("lbl_cep", "cep", "##.###-###"),
            ("lbl_endereco", "endereco", None),
            ("lbl_bairro", "bairro", None),
            ("lbl_cidade", "cidade", None),
        ]
        self.vars_tutor: dict[str, tk.StringVar] = {}
        self.entries_tutor: dict[str, ttk.Entry] = {}

        for i, (chave_lbl, var_name, mascara) in enumerate(campos):
            self._reg(ttk.Label(f, text=self._t(chave_lbl)), chave_lbl).grid(
                row=i, column=0, sticky="w", padx=10, pady=4
            )
            var = tk.StringVar()
            entry = ttk.Entry(f, width=40, textvariable=var)
            entry.grid(row=i, column=1, padx=10, pady=4, sticky="w")
            self.vars_tutor[var_name] = var
            self.entries_tutor[var_name] = entry

            if mascara:
                entry.bind(
                    "<KeyRelease>", lambda e, m=mascara: self._vincular_mascara(e, m)
                )

        r = len(campos)
        self._reg(ttk.Label(f, text=self._t("lbl_uf")), "lbl_uf").grid(
            row=r, column=0, sticky="w", padx=10, pady=4
        )
        self.var_uf = tk.StringVar()
        ttk.Combobox(
            f, values=UFS_BR, textvariable=self.var_uf, state="readonly", width=37
        ).grid(row=r, column=1, padx=10, pady=4, sticky="w")
        self.vars_tutor["uf"] = self.var_uf

        self.btn_salvar_tutor = self._reg(
            ttk.Button(f, text=self._t("save"), command=self.salvar_tutor),
            "save",
        )
        self.btn_salvar_tutor.grid(row=r + 1, column=1, pady=15, sticky="w", padx=10)

    def salvar_tutor(self) -> None:
        """Insere ou atualiza o tutor e vincula o CPF à sub-aba Pet."""
        assert self.db is not None
        v = {k: var.get().strip() for k, var in self.vars_tutor.items()}
        if not v["cpf"] or not v["nome"]:
            messagebox.showwarning(
                "Aviso", "CPF e Nome são obrigatórios para prosseguir!"
            )
            return

        try:
            tutor_existe = self.db.executar(
                "SELECT nome FROM tutor WHERE cpf = ?", (v["cpf"],)
            ).fetchone()

            if tutor_existe:
                decisao = messagebox.askyesno(
                    "Tutor Cadastrado",
                    f"O CPF {v['cpf']} já pertence a {tutor_existe['nome']}.\n\n"
                    "Deseja ATUALIZAR os dados deste tutor?\n"
                    "(Escolha 'Não' para manter os dados atuais e prosseguir para o Pet.)",
                )
                if decisao:
                    self.db.executar(
                        """
                        UPDATE tutor
                        SET nome=?, celular=?, email=?, cep=?, endereco=?,
                            bairro=?, cidade=?, uf=?, usuario_registro=?
                        WHERE cpf=?
                        """,
                        (
                            v["nome"],
                            v["celular"],
                            v["email"],
                            v["cep"],
                            v["endereco"],
                            v["bairro"],
                            v["cidade"],
                            v["uf"],
                            self.usuario_logado,
                            v["cpf"],
                        ),
                    )
                    messagebox.showinfo("Sucesso", "Dados do tutor atualizados!")
            else:
                self.db.executar(
                    "INSERT INTO tutor VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (
                        v["cpf"],
                        v["nome"],
                        v["celular"],
                        v["email"],
                        v["cep"],
                        v["endereco"],
                        v["bairro"],
                        v["cidade"],
                        v["uf"],
                        self.usuario_logado,
                    ),
                )
                messagebox.showinfo(
                    "Sucesso", "Tutor cadastrado! Avançando para o cadastro do Pet."
                )

            self._definir_entry_readonly(self.ent_pet_cpf, v["cpf"])
            self.sub_notebook.select(self.sub_abas["pet"])
        except sqlite3.Error as e:
            messagebox.showerror("Erro no Banco de Dados", str(e))

    # --------------------------------------------------------------------------
    # Sub-aba 2: Pet
    # --------------------------------------------------------------------------

    def construir_aba_pet(self) -> None:
        """Constrói o formulário de cadastro e edição de pets."""
        f = self.sub_abas["pet"]
        self._reg(ttk.Label(f, text=self._t("lbl_pet_cpf")), "lbl_pet_cpf").grid(
            row=0, column=0, sticky="w", padx=10, pady=5
        )
        self.ent_pet_cpf = ttk.Entry(f, width=40, state="readonly")
        self.ent_pet_cpf.grid(row=0, column=1, padx=10, pady=5, sticky="w")

        self._reg(ttk.Label(f, text=self._t("lbl_pet_nome")), "lbl_pet_nome").grid(
            row=1, column=0, sticky="w", padx=10, pady=5
        )
        self.ent_pet_nome = ttk.Entry(f, width=40)
        self.ent_pet_nome.grid(row=1, column=1, padx=10, pady=5, sticky="w")

        self._reg(ttk.Label(f, text=self._t("lbl_pet_tipo")), "lbl_pet_tipo").grid(
            row=2, column=0, sticky="w", padx=10, pady=5
        )
        self.cb_pet_tipo = ttk.Combobox(
            f, values=("Cão", "Gato"), state="readonly", width=37
        )
        self.cb_pet_tipo.grid(row=2, column=1, padx=10, pady=5, sticky="w")

        self._reg(ttk.Label(f, text=self._t("lbl_pet_raca")), "lbl_pet_raca").grid(
            row=3, column=0, sticky="w", padx=10, pady=5
        )
        self.ent_pet_raca = ttk.Entry(f, width=40)
        self.ent_pet_raca.grid(row=3, column=1, padx=10, pady=5, sticky="w")

        self._reg(ttk.Label(f, text=self._t("lbl_pet_porte")), "lbl_pet_porte").grid(
            row=4, column=0, sticky="w", padx=10, pady=5
        )
        self.cb_pet_porte = ttk.Combobox(
            f, values=("Pequeno", "Médio", "Grande"), state="readonly", width=37
        )
        self.cb_pet_porte.grid(row=4, column=1, padx=10, pady=5, sticky="w")

        self._reg(ttk.Label(f, text=self._t("lbl_pet_nasc")), "lbl_pet_nasc").grid(
            row=5, column=0, sticky="w", padx=10, pady=5
        )
        self.ent_pet_nasc = ttk.Entry(f, width=40)
        self.ent_pet_nasc.grid(row=5, column=1, padx=10, pady=5, sticky="w")
        self.ent_pet_nasc.bind(
            "<KeyRelease>", lambda e: self._vincular_mascara(e, "##/##/####")
        )
        self.ent_pet_nasc.bind("<FocusOut>", self.calcular_idade)

        self.lbl_idade = ttk.Label(
            f, text=f"{self._t('idade_prefix')}: -", font=("Arial", 9, "bold")
        )
        self.lbl_idade.grid(row=5, column=2, padx=5, sticky="w")

        self._reg(ttk.Label(f, text=self._t("lbl_pet_sexo")), "lbl_pet_sexo").grid(
            row=6, column=0, sticky="w", padx=10, pady=5
        )
        self.cb_pet_sexo = ttk.Combobox(
            f, values=("M", "F"), state="readonly", width=37
        )
        self.cb_pet_sexo.grid(row=6, column=1, padx=10, pady=5, sticky="w")

        self._reg(ttk.Label(f, text=self._t("lbl_pet_cor")), "lbl_pet_cor").grid(
            row=7, column=0, sticky="w", padx=10, pady=5
        )
        self.ent_pet_cor = ttk.Entry(f, width=40)
        self.ent_pet_cor.grid(row=7, column=1, padx=10, pady=5, sticky="w")

        self.btn_salvar_pet = self._reg(
            ttk.Button(f, text=self._t("save"), command=self.salvar_pet),
            "save",
        )
        self.btn_salvar_pet.grid(row=8, column=1, pady=15, sticky="w", padx=10)

    def calcular_idade(self, _event: tk.Event[Any] | None = None) -> bool:
        """Valida a data de nascimento informada e atualiza o rótulo de idade.

        Returns:
            ``True`` se a data for válida e não futura; ``False`` caso contrário.
        """
        texto_data = self.ent_pet_nasc.get().strip()
        if not texto_data:
            self.lbl_idade.config(text=f"{self._t('idade_prefix')}: -")
            return False
        try:
            nasc = datetime.datetime.strptime(texto_data, "%d/%m/%Y").date()
            hoje = datetime.date.today()
            if nasc > hoje:
                self.lbl_idade.config(
                    text=f"{self._t('idade_prefix')}: {self._t('idade_futura')}"
                )
                return False
            anos = (
                hoje.year
                - nasc.year
                - ((hoje.month, hoje.day) < (nasc.month, nasc.day))
            )
            self.lbl_idade.config(
                text=f"{self._t('idade_prefix')}: {anos} {self._t('idade_anos')}"
            )
            return True
        except ValueError:
            self.lbl_idade.config(
                text=f"{self._t('idade_prefix')}: {self._t('idade_invalida')}"
            )
            return False

    def _gerar_codigo_pet_unico(self) -> str:
        """Gera um código alfanumérico ``AAA-000`` garantindo unicidade no banco."""
        assert self.db is not None
        while True:
            letras = "".join(random.choices(string.ascii_uppercase, k=3))
            numeros = "".join(random.choices(string.digits, k=3))
            codigo = f"{letras}-{numeros}"
            if not self.db.executar(
                "SELECT 1 FROM pet WHERE codigo = ?", (codigo,)
            ).fetchone():
                return codigo

    def salvar_pet(self) -> None:
        """Salva ou atualiza o pet validando duplicidade por nome e data.

        Regra de negócio: um mesmo tutor pode registrar pets com o mesmo nome,
        desde que possuam datas de nascimento distintas. A comparação de nome
        utiliza ``NORMALIZAR()`` (ignora acentos, espaços extras e caixa).
        """
        assert self.db is not None
        cpf = self.ent_pet_cpf.get().strip()
        nome = self.ent_pet_nome.get().strip()
        tipo = self.cb_pet_tipo.get()
        raca = self.ent_pet_raca.get().strip()
        porte = self.cb_pet_porte.get()
        nasc = self.ent_pet_nasc.get().strip()
        sexo = self.cb_pet_sexo.get()
        cor = self.ent_pet_cor.get().strip()

        if not cpf:
            messagebox.showwarning("Aviso", "Cadastre um Tutor primeiro!")
            return
        if not (nome and tipo and porte and nasc and sexo):
            messagebox.showwarning(
                "Aviso", "Os campos marcados com * são obrigatórios!"
            )
            return
        if not self.calcular_idade():
            messagebox.showwarning(
                "Aviso", "Informe uma data de nascimento válida (DD/MM/AAAA)."
            )
            return

        duplicado = self.db.buscar_pet_duplicado(
            cpf, nome, nasc, ignorar_codigo=self.codigo_em_edicao
        )
        if duplicado:
            messagebox.showwarning(
                "Pet Duplicado",
                f"Este tutor já possui um pet chamado '{nome}' nascido em {nasc} "
                f"(Código: {duplicado['codigo']}).\n\n"
                "É permitido repetir o nome apenas com outra data de nascimento.",
            )
            return

        try:
            if self.codigo_em_edicao:
                codigo = self.codigo_em_edicao
                self.db.executar(
                    """
                    UPDATE pet
                    SET cpf_tutor=?, nome=?, tipo=?, raca=?, porte=?,
                        dt_nasc=?, sexo=?, cor=?, usuario_registro=?
                    WHERE codigo=?
                    """,
                    (
                        cpf,
                        nome,
                        tipo,
                        raca,
                        porte,
                        nasc,
                        sexo,
                        cor,
                        self.usuario_logado,
                        codigo,
                    ),
                )
                messagebox.showinfo("Sucesso", f"Pet código {codigo} atualizado!")
                self.codigo_em_edicao = None
                self.lbl_modo_cadastro.config(text="")
            else:
                codigo = self._gerar_codigo_pet_unico()
                self.db.executar(
                    "INSERT INTO pet VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (
                        codigo,
                        cpf,
                        nome,
                        tipo,
                        raca,
                        porte,
                        nasc,
                        sexo,
                        cor,
                        self.usuario_logado,
                    ),
                )
                messagebox.showinfo(
                    "Sucesso",
                    f"Pet registrado com o Código: {codigo}\nAvançando para Cuidados.",
                )

            self._definir_entry_readonly(self.ent_care_cod, codigo)
            self._definir_entry_readonly(self.ent_vax_cod, codigo)
            self.sub_notebook.select(self.sub_abas["care"])
        except sqlite3.Error as e:
            messagebox.showerror("Erro no Banco de Dados", str(e))

    # --------------------------------------------------------------------------
    # Sub-aba 3: Cuidados
    # --------------------------------------------------------------------------

    def construir_aba_cuidados(self) -> None:
        """Constrói o formulário de alimentação, horários e alergias do pet."""
        f = self.sub_abas["care"]
        self._reg(ttk.Label(f, text=self._t("lbl_cod_pet")), "lbl_cod_pet").grid(
            row=0, column=0, sticky="w", padx=10, pady=5
        )
        self.ent_care_cod = ttk.Entry(f, width=40, state="readonly")
        self.ent_care_cod.grid(row=0, column=1, padx=10, pady=5, sticky="w")

        self._reg(ttk.Label(f, text=self._t("lbl_comida")), "lbl_comida").grid(
            row=1, column=0, sticky="w", padx=10, pady=5
        )
        self.ent_care_comida = ttk.Entry(f, width=40)
        self.ent_care_comida.grid(row=1, column=1, padx=10, pady=5, sticky="w")

        self._reg(ttk.Label(f, text=self._t("lbl_hora")), "lbl_hora").grid(
            row=2, column=0, sticky="w", padx=10, pady=5
        )
        self.ent_care_hora = ttk.Entry(f, width=40)
        self.ent_care_hora.grid(row=2, column=1, padx=10, pady=5, sticky="w")

        self._reg(ttk.Label(f, text=self._t("lbl_alergia")), "lbl_alergia").grid(
            row=3, column=0, sticky="w", padx=10, pady=5
        )
        self.ent_care_alergia = ttk.Entry(f, width=40)
        self.ent_care_alergia.grid(row=3, column=1, padx=10, pady=5, sticky="w")

        self.btn_salvar_care = self._reg(
            ttk.Button(f, text=self._t("save"), command=self.salvar_cuidados),
            "save",
        )
        self.btn_salvar_care.grid(row=4, column=1, pady=15, sticky="w", padx=10)

    def salvar_cuidados(self) -> None:
        """Persiste ou substitui os cuidados do pet vinculado e avança para Vacinas."""
        assert self.db is not None
        cod = self.ent_care_cod.get().strip()
        comida = self.ent_care_comida.get().strip()
        hora = self.ent_care_hora.get().strip()
        alergia = self.ent_care_alergia.get().strip()

        if not cod:
            messagebox.showwarning("Aviso", "Falta o vínculo do código do pet!")
            return
        if not (comida and hora and alergia):
            messagebox.showwarning(
                "Aviso", "Todos os campos de cuidados são obrigatórios!"
            )
            return

        self.db.executar(
            "INSERT OR REPLACE INTO cuidados VALUES (?,?,?,?,?)",
            (cod, comida, hora, alergia, self.usuario_logado),
        )
        messagebox.showinfo("Sucesso", "Cuidados registrados! Avançando para Vacinas.")
        self.sub_notebook.select(self.sub_abas["vax"])

    # --------------------------------------------------------------------------
    # Sub-aba 4: Vacinas
    # --------------------------------------------------------------------------

    def construir_aba_vacinas(self) -> None:
        """Constrói o formulário e o histórico tabular de vacinação do pet."""
        f = self.sub_abas["vax"]
        self._reg(ttk.Label(f, text=self._t("lbl_cod_pet")), "lbl_cod_pet").grid(
            row=0, column=0, sticky="w", padx=10, pady=5
        )
        self.ent_vax_cod = ttk.Entry(f, width=40, state="readonly")
        self.ent_vax_cod.grid(row=0, column=1, padx=10, pady=5, sticky="w")

        campos = [
            ("lbl_vacina", "vacina"),
            ("lbl_protege", "protege"),
            ("lbl_duracao", "duracao"),
            ("lbl_proxima", "proxima"),
        ]
        self.ent_vax_inputs: dict[str, ttk.Entry] = {}
        for i, (chave_lbl, var_name) in enumerate(campos, start=1):
            self._reg(ttk.Label(f, text=self._t(chave_lbl)), chave_lbl).grid(
                row=i, column=0, sticky="w", padx=10, pady=5
            )
            entry = ttk.Entry(f, width=40)
            entry.grid(row=i, column=1, padx=10, pady=5, sticky="w")
            self.ent_vax_inputs[var_name] = entry
            if var_name == "proxima":
                entry.bind(
                    "<KeyRelease>", lambda e: self._vincular_mascara(e, "##/##/####")
                )

        frame_botoes = ttk.Frame(f)
        frame_botoes.grid(row=len(campos) + 1, column=1, pady=10, sticky="w", padx=10)
        self._reg(
            ttk.Button(
                frame_botoes, text=self._t("add_vax"), command=self.salvar_vacina
            ),
            "add_vax",
        ).pack(side="left", padx=5)
        self.btn_pular = self._reg(
            ttk.Button(
                frame_botoes, text=self._t("skip"), command=self.concluir_cadastro
            ),
            "skip",
        )
        self.btn_pular.pack(side="left", padx=5)

        colunas_vax = (
            ("vacina", "col_vacina"),
            ("protege", "col_protege"),
            ("duracao", "col_duracao"),
            ("proxima", "col_proxima"),
        )
        self.tree_vax = self._reg_tree(
            ttk.Treeview(
                f, columns=[c[0] for c in colunas_vax], show="headings", height=5
            ),
            colunas_vax,
        )
        for col_id, chave in colunas_vax:
            self.tree_vax.heading(col_id, text=self._t(chave))
            self.tree_vax.column(col_id, width=160)
        self.tree_vax.grid(
            row=len(campos) + 2, column=0, columnspan=3, pady=10, padx=10, sticky="nsew"
        )

    def salvar_vacina(self) -> None:
        """Registra uma nova dose de vacina vinculada ao pet atual."""
        assert self.db is not None
        cod = self.ent_vax_cod.get().strip()
        v = {k: e.get().strip() for k, e in self.ent_vax_inputs.items()}

        if not cod:
            messagebox.showwarning("Aviso", "Falta o vínculo do código do pet!")
            return
        if not v["vacina"]:
            messagebox.showwarning("Aviso", "Insira pelo menos o nome da vacina!")
            return

        self.db.executar(
            """
            INSERT INTO vacinas (codigo_pet, vacina, protege, duracao, proxima_dose, usuario_registro)
            VALUES (?,?,?,?,?,?)
            """,
            (
                cod,
                v["vacina"],
                v["protege"],
                v["duracao"],
                v["proxima"],
                self.usuario_logado,
            ),
        )
        self.tree_vax.insert(
            "", tk.END, values=(v["vacina"], v["protege"], v["duracao"], v["proxima"])
        )
        messagebox.showinfo("Sucesso", "Vacina adicionada ao histórico do Pet!")
        for entry in self.ent_vax_inputs.values():
            entry.delete(0, tk.END)

    def concluir_cadastro(self) -> None:
        """Finaliza o fluxo de cadastro, limpa os campos e abre a aba Consulta."""
        self.limpar_cadastro(silencioso=True)
        messagebox.showinfo("Finalizado", "Dados salvos e fluxo de abas concluído!")
        self.notebook.select(self.abas["search"])

    # --------------------------------------------------------------------------
    # Aba 5: Consulta Rápida
    # --------------------------------------------------------------------------

    def construir_aba_consulta(self) -> None:
        """Constrói a aba de consulta rápida por CPF do tutor ou Código do Pet."""
        f = self.abas["search"]
        frame_opcoes = ttk.Frame(f)
        frame_opcoes.pack(pady=5)

        self.var_busca_tipo = tk.StringVar(value="CPF")
        self._reg(
            ttk.Radiobutton(
                frame_opcoes,
                text=self._t("rb_cpf"),
                variable=self.var_busca_tipo,
                value="CPF",
                command=lambda: self.ent_busca.delete(0, tk.END),
            ),
            "rb_cpf",
        ).pack(side="left", padx=10)
        self._reg(
            ttk.Radiobutton(
                frame_opcoes,
                text=self._t("rb_cod"),
                variable=self.var_busca_tipo,
                value="COD",
                command=lambda: self.ent_busca.delete(0, tk.END),
            ),
            "rb_cod",
        ).pack(side="left", padx=10)

        self.ent_busca = ttk.Entry(f, width=30)
        self.ent_busca.pack(pady=5)
        self.ent_busca.bind(
            "<KeyRelease>", lambda e: self.formatar_campo_busca(e, self.var_busca_tipo)
        )

        self._reg(
            ttk.Button(f, text=self._t("btn_search"), command=self.consultar),
            "btn_search",
        ).pack(pady=5)
        self.txt_resultado = tk.Text(f, height=12, width=85)
        self.txt_resultado.pack(pady=10, padx=10)

    def _buscar_pets(self, tipo: str, termo: str) -> list[sqlite3.Row]:
        """Retorna os pets correspondentes ao CPF do tutor ou código do pet.

        Args:
            tipo: Critério de busca (``"CPF"`` ou ``"COD"``).
            termo: Valor formatado a ser pesquisado.

        Returns:
            Lista de registros ``sqlite3.Row`` da tabela ``pet``.
        """
        assert self.db is not None
        coluna = "cpf_tutor" if tipo == "CPF" else "codigo"
        return self.db.executar(
            f"SELECT * FROM pet WHERE {coluna} = ?", (termo,)
        ).fetchall()

    def consultar(self) -> None:
        """Executa a pesquisa rápida e exibe o resumo dos pets encontrados."""
        termo = self.ent_busca.get().strip()
        self.txt_resultado.delete("1.0", tk.END)
        if not termo:
            return

        pets = self._buscar_pets(self.var_busca_tipo.get(), termo)
        if not pets:
            self.txt_resultado.insert(
                tk.END, "Nenhum pet localizado com este critério."
            )
            return

        for p in pets:
            self.txt_resultado.insert(
                tk.END,
                f"CÓD: {p['codigo']} | NOME: {p['nome']} | TIPO: {p['tipo']} "
                f"| RAÇA: {p['raca']} | SEXO: {p['sexo']}\n",
            )

    # --------------------------------------------------------------------------
    # Aba 6: Relatório Clínico (PDF)
    # --------------------------------------------------------------------------

    def construir_aba_relatorio(self) -> None:
        """Constrói a aba de pré-visualização e exportação de relatório PDF."""
        f = self.abas["report"]
        frame_opcoes = ttk.Frame(f)
        frame_opcoes.pack(pady=5)

        self.var_rel_tipo = tk.StringVar(value="CPF")
        self._reg(
            ttk.Radiobutton(
                frame_opcoes,
                text=self._t("rb_cpf"),
                variable=self.var_rel_tipo,
                value="CPF",
                command=lambda: self.ent_rel_busca.delete(0, tk.END),
            ),
            "rb_cpf",
        ).pack(side="left", padx=10)
        self._reg(
            ttk.Radiobutton(
                frame_opcoes,
                text=self._t("rb_cod"),
                variable=self.var_rel_tipo,
                value="COD",
                command=lambda: self.ent_rel_busca.delete(0, tk.END),
            ),
            "rb_cod",
        ).pack(side="left", padx=10)

        frame_busca = ttk.Frame(f)
        frame_busca.pack(pady=5)
        self.ent_rel_busca = ttk.Entry(frame_busca, width=30)
        self.ent_rel_busca.pack(side="left", padx=5)
        self.ent_rel_busca.bind(
            "<KeyRelease>", lambda e: self.formatar_campo_busca(e, self.var_rel_tipo)
        )

        self._reg(
            ttk.Button(
                frame_busca, text=self._t("btn_load"), command=self.carregar_relatorio
            ),
            "btn_load",
        ).pack(side="left")
        self.txt_relatorio = tk.Text(f, height=15, width=85)
        self.txt_relatorio.pack(pady=10, padx=10)
        self.btn_pdf = self._reg(
            ttk.Button(f, text=self._t("gen_pdf"), command=self.gerar_pdf),
            "gen_pdf",
        )
        self.btn_pdf.pack(pady=5)

    def carregar_relatorio(self) -> None:
        """Consolida os dados do tutor e de todos os seus pets na área de relatório."""
        assert self.db is not None
        termo = self.ent_rel_busca.get().strip()
        self.txt_relatorio.delete("1.0", tk.END)
        self.relatorio_dados = None
        if not termo:
            return

        pets = self._buscar_pets(self.var_rel_tipo.get(), termo)
        if not pets:
            self.txt_relatorio.insert(tk.END, "Nenhum registro encontrado.")
            return

        tutor = self.db.executar(
            "SELECT * FROM tutor WHERE cpf = ?", (pets[0]["cpf_tutor"],)
        ).fetchone()

        linhas = [
            "========== RELATÓRIO CLÍNICO ==========",
            "",
            "--- DADOS DO TUTOR ---",
            f"Nome: {tutor['nome']} | CPF: {tutor['cpf']} | Celular: {tutor['celular']}",
            f"E-mail: {tutor['email']} | Endereço: {tutor['endereco']}, {tutor['bairro']} - {tutor['cidade']}/{tutor['uf']} - CEP: {tutor['cep']}",
            f"[Registrado/Atualizado por: {tutor['usuario_registro']}]",
            f"Total de Pets listados: {len(pets)}",
            "",
        ]

        for idx, pet in enumerate(pets, start=1):
            cuidados = self.db.executar(
                "SELECT * FROM cuidados WHERE codigo_pet = ?", (pet["codigo"],)
            ).fetchone()
            vacinas = self.db.executar(
                "SELECT * FROM vacinas WHERE codigo_pet = ?", (pet["codigo"],)
            ).fetchall()

            linhas.extend(
                [
                    f"========== PET {idx} DE {len(pets)} ==========",
                    f"Nome: {pet['nome']} | Código: {pet['codigo']} | Tipo: {pet['tipo']} | Raça: {pet['raca']}",
                    f"Porte: {pet['porte']} | Nasc.: {pet['dt_nasc']} | Sexo: {pet['sexo']} | Cor: {pet['cor']}",
                    f"[Registrado/Atualizado por: {pet['usuario_registro']}]",
                    "",
                ]
            )

            if cuidados:
                linhas.extend(
                    [
                        "--- CUIDADOS ---",
                        f"Alimentação: {cuidados['alimentacao']}",
                        f"Horários: {cuidados['horarios']}",
                        f"Alergias: {cuidados['alergias']}",
                        f"[Registrado/Atualizado por: {cuidados['usuario_registro']}]",
                        "",
                    ]
                )

            if vacinas:
                linhas.append("--- VACINAS ---")
                for v in vacinas:
                    linhas.append(
                        f"- {v['vacina']} (Protege: {v['protege']} | Duração: {v['duracao']} "
                        f"| Próx. Dose: {v['proxima_dose']}) [por: {v['usuario_registro']}]"
                    )
                linhas.append("")

        texto = "\n".join(linhas)
        self.txt_relatorio.insert(tk.END, texto)
        self.relatorio_dados = {"tutor": tutor, "pets": pets, "texto": texto}

    def gerar_pdf(self) -> None:
        """Exporta o conteúdo carregado em ``self.relatorio_dados`` para PDF."""
        if not self.relatorio_dados:
            messagebox.showwarning("Aviso", "Por favor, carregue os dados primeiro.")
            return

        tutor = self.relatorio_dados["tutor"]
        pets = self.relatorio_dados["pets"]
        cpf_limpo = tutor["cpf"].replace(".", "").replace("-", "")
        identificador = (
            pets[0]["codigo"].replace("-", "") if len(pets) == 1 else "TODOS_PETS"
        )
        agora = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        nome_arquivo = f"{cpf_limpo}.{identificador}.{agora}.pdf"

        caminho_salvar = filedialog.asksaveasfilename(
            defaultextension=".pdf",
            initialfile=nome_arquivo,
            title="Salvar Relatório PDF",
            filetypes=[("PDF Files", "*.pdf")],
        )
        if not caminho_salvar:
            return

        pdf = FPDF()
        pdf.add_page()
        pdf.set_font("Helvetica", size=11)
        for linha in self.relatorio_dados["texto"].splitlines():
            texto_limpo = linha.encode("latin-1", "replace").decode("latin-1")
            pdf.multi_cell(0, 6, texto_limpo)

        try:
            pdf.output(caminho_salvar)
            messagebox.showinfo(
                "Sucesso", f"Documento salvo com sucesso em:\n{caminho_salvar}"
            )
        except OSError as e:
            messagebox.showerror("Erro ao salvar PDF", str(e))

    # --------------------------------------------------------------------------
    # Aba 7: Manutenção / Exclusão (Restrito ao ADM)
    # --------------------------------------------------------------------------

    def construir_aba_exclusao(self) -> None:
        """Constrói a aba administrativa de edição e exclusão de registros."""
        f = self.abas["delete"]
        frame_opcoes = ttk.Frame(f)
        frame_opcoes.pack(pady=5)

        self.var_mod_tipo = tk.StringVar(value="CPF")
        self._reg(
            ttk.Radiobutton(
                frame_opcoes,
                text=self._t("rb_cpf"),
                variable=self.var_mod_tipo,
                value="CPF",
                command=lambda: self.ent_mod_busca.delete(0, tk.END),
            ),
            "rb_cpf",
        ).pack(side="left", padx=10)
        self._reg(
            ttk.Radiobutton(
                frame_opcoes,
                text=self._t("rb_cod"),
                variable=self.var_mod_tipo,
                value="COD",
                command=lambda: self.ent_mod_busca.delete(0, tk.END),
            ),
            "rb_cod",
        ).pack(side="left", padx=10)

        frame_busca = ttk.Frame(f)
        frame_busca.pack(pady=5)
        self.ent_mod_busca = ttk.Entry(frame_busca, width=30)
        self.ent_mod_busca.pack(side="left", padx=5)
        self.ent_mod_busca.bind(
            "<KeyRelease>", lambda e: self.formatar_campo_busca(e, self.var_mod_tipo)
        )

        self._reg(
            ttk.Button(frame_busca, text=self._t("btn_find"), command=self.buscar_mod),
            "btn_find",
        ).pack(side="left")

        colunas_mod = (
            ("codigo", "col_codigo"),
            ("nome_pet", "col_nome_pet"),
            ("cpf_tutor", "col_cpf_tutor"),
        )
        self.tree_mod = self._reg_tree(
            ttk.Treeview(
                f, columns=[c[0] for c in colunas_mod], show="headings", height=6
            ),
            colunas_mod,
        )
        for col_id, chave in colunas_mod:
            self.tree_mod.heading(col_id, text=self._t(chave))
        self.tree_mod.pack(pady=10, fill="x", padx=10)

        frame_acoes = ttk.Frame(f)
        frame_acoes.pack(pady=10)
        self._reg(
            ttk.Button(
                frame_acoes, text=self._t("mod_btn"), command=self.carregar_modificacao
            ),
            "mod_btn",
        ).pack(side="left", padx=10)
        self.btn_excluir = self._reg(
            ttk.Button(frame_acoes, text=self._t("del_btn"), command=self.excluir),
            "del_btn",
        )
        self.btn_excluir.pack(side="left", padx=10)

    def buscar_mod(self) -> None:
        """Popula o ``Treeview`` administrativo com os pets encontrados."""
        termo = self.ent_mod_busca.get().strip()
        self.tree_mod.delete(*self.tree_mod.get_children())
        if not termo:
            return

        for p in self._buscar_pets(self.var_mod_tipo.get(), termo):
            self.tree_mod.insert(
                "", tk.END, values=(p["codigo"], p["nome"], p["cpf_tutor"])
            )

    def excluir(self) -> None:
        """Confirma e exclui o pet selecionado e seus dados dependentes."""
        assert self.db is not None
        selecionado = self.tree_mod.selection()
        if not selecionado:
            messagebox.showwarning("Aviso", "Selecione um registro na lista.")
            return

        codigo_pet = self.tree_mod.item(selecionado[0], "values")[0]
        if messagebox.askyesno(
            "Confirmação",
            f"Deseja realmente excluir todos os dados do pet {codigo_pet}?",
        ):
            self.db.excluir_pet_cascata(codigo_pet)
            self.tree_mod.delete(selecionado[0])
            messagebox.showinfo("Sucesso", "Registros removidos com sucesso.")

    def carregar_modificacao(self) -> None:
        """Carrega Tutor, Pet, Cuidados e Vacinas no formulário em Modo de Edição."""
        assert self.db is not None
        selecionado = self.tree_mod.selection()
        if not selecionado:
            messagebox.showwarning("Aviso", "Selecione um registro na lista.")
            return

        codigo_pet, _, cpf_tutor = self.tree_mod.item(selecionado[0], "values")

        tutor = self.db.executar(
            "SELECT * FROM tutor WHERE cpf = ?", (cpf_tutor,)
        ).fetchone()
        pet = self.db.executar(
            "SELECT * FROM pet WHERE codigo = ?", (codigo_pet,)
        ).fetchone()
        cuidados = self.db.executar(
            "SELECT * FROM cuidados WHERE codigo_pet = ?", (codigo_pet,)
        ).fetchone()
        vacinas = self.db.executar(
            "SELECT * FROM vacinas WHERE codigo_pet = ?", (codigo_pet,)
        ).fetchall()

        for chave in (
            "cpf",
            "nome",
            "celular",
            "email",
            "cep",
            "endereco",
            "bairro",
            "cidade",
            "uf",
        ):
            self.vars_tutor[chave].set(tutor[chave] or "")

        self._definir_entry_readonly(self.ent_pet_cpf, pet["cpf_tutor"])
        self.ent_pet_nome.delete(0, tk.END)
        self.ent_pet_nome.insert(0, pet["nome"])
        self.cb_pet_tipo.set(pet["tipo"] or "")
        self.ent_pet_raca.delete(0, tk.END)
        self.ent_pet_raca.insert(0, pet["raca"] or "")
        self.cb_pet_porte.set(pet["porte"] or "")
        self.ent_pet_nasc.delete(0, tk.END)
        self.ent_pet_nasc.insert(0, pet["dt_nasc"] or "")
        self.calcular_idade()
        self.cb_pet_sexo.set(pet["sexo"] or "")
        self.ent_pet_cor.delete(0, tk.END)
        self.ent_pet_cor.insert(0, pet["cor"] or "")

        self.codigo_em_edicao = codigo_pet
        self.lbl_modo_cadastro.config(
            text=f"{self._t('edit_mode')} {codigo_pet}", foreground="#d9534f"
        )
        self._definir_entry_readonly(self.ent_care_cod, codigo_pet)
        self._definir_entry_readonly(self.ent_vax_cod, codigo_pet)

        self.ent_care_comida.delete(0, tk.END)
        self.ent_care_hora.delete(0, tk.END)
        self.ent_care_alergia.delete(0, tk.END)
        if cuidados:
            self.ent_care_comida.insert(0, cuidados["alimentacao"] or "")
            self.ent_care_hora.insert(0, cuidados["horarios"] or "")
            self.ent_care_alergia.insert(0, cuidados["alergias"] or "")

        self.tree_vax.delete(*self.tree_vax.get_children())
        for v in vacinas:
            self.tree_vax.insert(
                "",
                tk.END,
                values=(v["vacina"], v["protege"], v["duracao"], v["proxima_dose"]),
            )

        self.notebook.select(self.abas["cadastro"])
        self.sub_notebook.select(self.sub_abas["tutor"])
        messagebox.showinfo(
            "Modo de Edição",
            "Dados carregados com sucesso!\n"
            "Altere os campos na aba de Cadastro e clique em 'Salvar' para atualizar o banco.\n"
            "Para cancelar, clique em 'Novo Cadastro / Limpar'.",
        )

    # --------------------------------------------------------------------------
    # Aba 8: Ajustes Globais (Idioma e Tema)
    # --------------------------------------------------------------------------

    def construir_aba_ajustes(self) -> None:
        """Constrói os seletores de idioma (PT-BR / EN-US) e tema (Claro / Escuro)."""
        f = self.abas["settings"]
        self._reg(ttk.Label(f, text=self._t("lbl_lang")), "lbl_lang").pack(pady=10)
        self.var_lang = tk.StringVar(value=self.idioma)
        ttk.Radiobutton(
            f,
            text="Português-BR",
            variable=self.var_lang,
            value="BR",
            command=self.mudar_idioma,
        ).pack()
        ttk.Radiobutton(
            f,
            text="English-USA",
            variable=self.var_lang,
            value="EN",
            command=self.mudar_idioma,
        ).pack()

        self._reg(ttk.Label(f, text=self._t("lbl_theme")), "lbl_theme").pack(pady=10)
        self.var_tema = tk.StringVar(value="Escuro" if self.tema_escuro else "Claro")
        self._reg(
            ttk.Radiobutton(
                f,
                text=self._t("theme_light"),
                variable=self.var_tema,
                value="Claro",
                command=self.mudar_tema,
            ),
            "theme_light",
        ).pack()
        self._reg(
            ttk.Radiobutton(
                f,
                text=self._t("theme_dark"),
                variable=self.var_tema,
                value="Escuro",
                command=self.mudar_tema,
            ),
            "theme_dark",
        ).pack()

    # --------------------------------------------------------------------------
    # Aba 9: Dedicatória (Visível para ADM e OPER)
    # --------------------------------------------------------------------------

    def _localizar_imagem_dedicatoria(self) -> Path | None:
        """Localiza a imagem da dedicatória na pasta ``assets/`` do projeto."""
        nome_arquivo = "Maggie - Dedicatória.png"
        base_dir = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
        candidatos = (
            base_dir / "assets" / nome_arquivo,
            base_dir / nome_arquivo,
        )
        for caminho in candidatos:
            if caminho.exists():
                return caminho
        return None

    def construir_aba_dedicatoria(self) -> None:
        """Exibe a imagem da dedicatória redimensionada e centralizada na aba."""
        f = self.abas["dedication"]
        caminho_img = self._localizar_imagem_dedicatoria()

        if not caminho_img:
            ttk.Label(
                f,
                text="Imagem da dedicatória não encontrada.\n"
                "Coloque 'Maggie - Dedicatória.png' na pasta 'assets/' do projeto.",
                justify="center",
            ).pack(expand=True)
            return

        with Image.open(caminho_img) as img:
            img.thumbnail((760, 540), Image.Resampling.LANCZOS)
            self._img_dedicatoria = ImageTk.PhotoImage(img)

        ttk.Label(f, image=self._img_dedicatoria).pack(expand=True, padx=10, pady=10)

    def mudar_idioma(self) -> None:
        """Atualiza todos os textos registrados na interface para o idioma escolhido."""
        self.idioma = self.var_lang.get()

        for key, frame in self.abas.items():
            self.notebook.tab(frame, text=self._t(key))
        for key, frame in self.sub_abas.items():
            self.sub_notebook.tab(frame, text=self._t(key))

        for widget, chave in self._i18n_widgets:
            widget.config(text=self._t(chave))

        for tree, colunas_chaves in self._i18n_trees:
            for col_id, chave in colunas_chaves:
                tree.heading(col_id, text=self._t(chave))

        self.lbl_usuario_logado.config(
            text=f"{self._t('logged_as')}: {self.usuario_logado}"
        )
        if self.codigo_em_edicao:
            self.lbl_modo_cadastro.config(
                text=f"{self._t('edit_mode')} {self.codigo_em_edicao}"
            )
        self.calcular_idade()

    def mudar_tema(self) -> None:
        """Alterna a flag de tema escuro e reaplica os estilos da interface."""
        self.tema_escuro = self.var_tema.get() == "Escuro"
        self.aplicar_tema()

    def aplicar_tema(self) -> None:
        """Aplica a paleta de cores do tema ativo nos widgets ``ttk`` e ``tk``."""
        if self.tema_escuro:
            bg_color, fg_color = "#2e2e2e", "#ffffff"
            tab_barra, tab_inativa, tab_ativa, tab_hover = (
                "#1e1e1e",
                "#454545",
                "#2e2e2e",
                "#555555",
            )
            btn_bg, text_bg = "#4a4a4a", "#1e1e1e"
        else:
            bg_color, fg_color = "#f0f0f0", "#000000"
            tab_barra, tab_inativa, tab_ativa, tab_hover = (
                "#e0e0e0",
                "#d9d9d9",
                "#f0f0f0",
                "#e8e8e8",
            )
            btn_bg, text_bg = "#e0e0e0", "#ffffff"

        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TNotebook", background=tab_barra, borderwidth=0)
        style.configure(
            "TNotebook.Tab",
            background=tab_inativa,
            foreground=fg_color,
            padding=[10, 5],
        )
        style.map(
            "TNotebook.Tab",
            background=[("selected", tab_ativa), ("active", tab_hover)],
            foreground=[("selected", fg_color)],
        )
        style.configure("TFrame", background=bg_color)
        style.configure("TLabel", background=bg_color, foreground=fg_color)
        style.configure("TButton", background=btn_bg, foreground=fg_color)
        style.configure("TRadiobutton", background=bg_color, foreground=fg_color)

        self.root.configure(bg=bg_color)
        self.header_autoria.configure(background=bg_color, foreground=fg_color)

        for widget_nome in ("txt_resultado", "txt_relatorio"):
            widget = getattr(self, widget_nome, None)
            if widget is not None:
                widget.configure(bg=text_bg, fg=fg_color, insertbackground=fg_color)


def main() -> None:
    """Ponto de entrada da aplicação desktop Maggie - Gestão Pet Clinic."""
    root = tk.Tk()
    AppPet(root)
    root.mainloop()


if __name__ == "__main__":
    main()
