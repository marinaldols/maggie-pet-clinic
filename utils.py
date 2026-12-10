"""Utilitários, constantes globais e internacionalização do Maggie - Gestão Pet Clinic (MVP).

Autor:
    Marinaldo Laranjeira de Souza (https://github.com/marinaldols)
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import unicodedata

# ==============================================================================
# CONSTANTES GLOBAIS E INTERNACIONALIZAÇÃO (i18n)
# ==============================================================================

AUTOR_EXIBICAO: str = "github.com/marinaldols"

TECLAS_NAVEGACAO: set[str] = {
    "BackSpace",
    "Delete",
    "Left",
    "Right",
    "Up",
    "Down",
    "Tab",
}

UFS_BR: tuple[str, ...] = (
    "AC",
    "AL",
    "AP",
    "AM",
    "BA",
    "CE",
    "DF",
    "ES",
    "GO",
    "MA",
    "MT",
    "MS",
    "MG",
    "PA",
    "PB",
    "PR",
    "PE",
    "PI",
    "RJ",
    "RN",
    "RS",
    "RO",
    "RR",
    "SC",
    "SP",
    "SE",
    "TO",
)

PBKDF2_ITERATIONS: int = 100_000

TEXTOS: dict[str, dict[str, str]] = {
    "BR": {
        "cadastro": "Cadastro",
        "tutor": "Tutor",
        "pet": "Pet",
        "care": "Cuidados",
        "vax": "Vacinas",
        "search": "Consultar",
        "report": "Relatório",
        "delete": "Modificar/Excluir",
        "settings": "Ajustes",
        "dedication": "Dedicatória",
        "logged_as": "Logado como",
        "edit_mode": "Modo de Edição ativo: Pet",
        "save": "Salvar e Continuar",
        "new_reg": "Novo Cadastro / Limpar",
        "gen_pdf": "Escolher Pasta e Gerar PDF",
        "del_btn": "Excluir Selecionado",
        "mod_btn": "Modificar Selecionado",
        "skip": "Pular / Concluir Cadastro",
        "logout": "Sair do Sistema",
        "add_vax": "Adicionar Vacina",
        "btn_search": "Consultar",
        "btn_load": "Carregar Dados",
        "btn_find": "Buscar",
        "lbl_cpf": "CPF *:",
        "lbl_nome": "Nome *:",
        "lbl_celular": "Celular:",
        "lbl_email": "E-mail:",
        "lbl_cep": "CEP:",
        "lbl_endereco": "Endereço:",
        "lbl_bairro": "Bairro:",
        "lbl_cidade": "Cidade:",
        "lbl_uf": "UF:",
        "lbl_pet_cpf": "CPF do Tutor (Vinculado):",
        "lbl_pet_nome": "Nome do Pet *:",
        "lbl_pet_tipo": "Tipo *:",
        "lbl_pet_raca": "Raça:",
        "lbl_pet_porte": "Porte *:",
        "lbl_pet_nasc": "Data de Nasc. (DD/MM/AAAA) *:",
        "lbl_pet_sexo": "Sexo *:",
        "lbl_pet_cor": "Cor:",
        "idade_prefix": "Idade",
        "idade_anos": "anos",
        "idade_invalida": "Inválida",
        "idade_futura": "Data futura",
        "lbl_cod_pet": "Código do Pet (Vinculado):",
        "lbl_comida": "O que come *:",
        "lbl_hora": "Hora das refeições *:",
        "lbl_alergia": "Alérgico a o quê? *:",
        "lbl_vacina": "Vacina:",
        "lbl_protege": "Protege contra:",
        "lbl_duracao": "Duração:",
        "lbl_proxima": "Próxima Dose (Data):",
        "col_vacina": "Vacina",
        "col_protege": "Protege",
        "col_duracao": "Duração",
        "col_proxima": "Próxima",
        "rb_cpf": "CPF do Dono",
        "rb_cod": "Cód. do Pet",
        "col_codigo": "Código",
        "col_nome_pet": "Nome do Pet",
        "col_cpf_tutor": "CPF do Tutor",
        "lbl_lang": "Idioma / Language:",
        "lbl_theme": "Tema / Theme:",
        "theme_light": "Modo Claro",
        "theme_dark": "Modo Escuro",
    },
    "EN": {
        "cadastro": "Registration",
        "tutor": "Owner",
        "pet": "Pet",
        "care": "Care",
        "vax": "Vaccines",
        "search": "Search",
        "report": "Report",
        "delete": "Modify/Delete",
        "settings": "Settings",
        "dedication": "Dedication",
        "logged_as": "Logged in as",
        "edit_mode": "Edit Mode active: Pet",
        "save": "Save & Continue",
        "new_reg": "New Registration / Clear",
        "gen_pdf": "Choose Folder & Generate PDF",
        "del_btn": "Delete Selected",
        "mod_btn": "Modify Selected",
        "skip": "Skip / Finish",
        "logout": "Logout",
        "add_vax": "Add Vaccine",
        "btn_search": "Search",
        "btn_load": "Load Data",
        "btn_find": "Find",
        "lbl_cpf": "CPF (ID) *:",
        "lbl_nome": "Name *:",
        "lbl_celular": "Mobile:",
        "lbl_email": "E-mail:",
        "lbl_cep": "ZIP Code:",
        "lbl_endereco": "Address:",
        "lbl_bairro": "Neighborhood:",
        "lbl_cidade": "City:",
        "lbl_uf": "State:",
        "lbl_pet_cpf": "Owner CPF (Linked):",
        "lbl_pet_nome": "Pet Name *:",
        "lbl_pet_tipo": "Species *:",
        "lbl_pet_raca": "Breed:",
        "lbl_pet_porte": "Size *:",
        "lbl_pet_nasc": "Birth Date (DD/MM/YYYY) *:",
        "lbl_pet_sexo": "Sex *:",
        "lbl_pet_cor": "Color:",
        "idade_prefix": "Age",
        "idade_anos": "years",
        "idade_invalida": "Invalid",
        "idade_futura": "Future date",
        "lbl_cod_pet": "Pet Code (Linked):",
        "lbl_comida": "Diet / Food *:",
        "lbl_hora": "Feeding Schedule *:",
        "lbl_alergia": "Allergies *:",
        "lbl_vacina": "Vaccine:",
        "lbl_protege": "Protects against:",
        "lbl_duracao": "Duration:",
        "lbl_proxima": "Next Dose (Date):",
        "col_vacina": "Vaccine",
        "col_protege": "Protects",
        "col_duracao": "Duration",
        "col_proxima": "Next Dose",
        "rb_cpf": "Owner CPF",
        "rb_cod": "Pet Code",
        "col_codigo": "Code",
        "col_nome_pet": "Pet Name",
        "col_cpf_tutor": "Owner CPF",
        "lbl_lang": "Idioma / Language:",
        "lbl_theme": "Tema / Theme:",
        "theme_light": "Light Mode",
        "theme_dark": "Dark Mode",
    },
}


# ==============================================================================
# FUNÇÕES UTILITÁRIAS (NORMALIZAÇÃO, CRIPTOGRAFIA E MÁSCARAS)
# ==============================================================================


def normalizar_texto(texto: str | None) -> str:
    """Normaliza uma string removendo acentos, espaços externos e caixa.

    Utiliza decomposição Unicode NFKD e ``casefold()`` para garantir comparações
    insensíveis a acentuação e maiúsculas/minúsculas (ex.: ``"Tóbi" == "tobi"``).

    Args:
        texto: Texto de entrada a ser normalizado.

    Returns:
        String normalizada em minúsculas sem marcas diacríticas.
    """
    if not texto:
        return ""
    decomposto = unicodedata.normalize("NFKD", texto.strip())
    sem_acentos = "".join(c for c in decomposto if not unicodedata.combining(c))
    return sem_acentos.casefold()


def gerar_hash_senha(senha: str, salt_hex: str | None = None) -> tuple[str, str]:
    """Deriva um hash seguro de senha usando PBKDF2-HMAC-SHA256.

    Args:
        senha: Senha em texto puro.
        salt_hex: Salt em formato hexadecimal. Se ``None``, gera um salt
            aleatório criptograficamente seguro de 16 bytes.

    Returns:
        Tupla ``(salt_hex, hash_hex)`` pronta para persistência.
    """
    salt = bytes.fromhex(salt_hex) if salt_hex else secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", senha.encode("utf-8"), salt, PBKDF2_ITERATIONS
    )
    return salt.hex(), digest.hex()


def verificar_senha(senha: str, salt_hex: str, hash_esperado: str) -> bool:
    """Valida uma senha contra o hash armazenado em tempo constante.

    Args:
        senha: Senha informada pelo usuário.
        salt_hex: Salt hexadecimal associado ao registro.
        hash_esperado: Hash hexadecimal previamente persistido.

    Returns:
        ``True`` se a senha corresponder ao hash; ``False`` caso contrário.
    """
    _, hash_calculado = gerar_hash_senha(senha, salt_hex)
    return hmac.compare_digest(hash_calculado, hash_esperado)


def aplicar_mascara(texto: str, padrao: str, alfanumerico: bool = False) -> str:
    """Formata uma string de acordo com uma máscara baseada no marcador ``#``.

    Args:
        texto: Conteúdo bruto digitado pelo usuário.
        padrao: Molde de formatação (ex.: ``"###.###.###-##"``, ``"##/##/####"``).
        alfanumerico: Se ``True``, mantém letras (em maiúsculas) e dígitos;
            se ``False``, mantém apenas dígitos numéricos.

    Returns:
        Texto formatado respeitando o tamanho máximo definido pelo padrão.
    """
    limite = padrao.count("#")
    if alfanumerico:
        chars = "".join(c for c in texto if c.isalnum()).upper()[:limite]
    else:
        chars = "".join(c for c in texto if c.isdigit())[:limite]

    resultado: list[str] = []
    idx = 0
    for simbolo in padrao:
        if idx >= len(chars):
            break
        if simbolo == "#":
            resultado.append(chars[idx])
            idx += 1
        else:
            resultado.append(simbolo)
    return "".join(resultado)
