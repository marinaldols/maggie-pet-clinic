# Maggie - Gestão Pet Clinic (MVP)

Sistema desktop de CRM e prontuário clínico desenvolvido em **Python**, **Tkinter/ttk** e **SQLite**, voltado para a rotina administrativa de petshops e clínicas veterinárias.

## Principais Recursos

- **Controle de Acesso por Perfis (RBAC):** separação entre Administrador (`ADM`) e Operador (`OPER`), ocultando a aba de manutenção/exclusão para operadores.
- **Segurança de Credenciais:** derivação de senhas com `PBKDF2-HMAC-SHA256`, salt aleatório por usuário e comparação em tempo constante (`hmac.compare_digest`).
- **Persistência SQLite com Integridade Referencial:** `PRAGMA foreign_keys = ON`, transações atômicas, exclusão em cascata e função SQL Unicode customizada (`NORMALIZAR`) para impedir cadastro duplicado de pets (mesmo tutor, mesmo nome normalizado e mesma data de nascimento).
- **Fluxo Guiado em Abas:** cadastro integrado de **Tutor → Pet → Cuidados → Vacinas**, além de **Consulta Rápida**, **Relatório Clínico em PDF** (`fpdf2`), **Manutenção/Exclusão**, **Ajustes** e **Dedicatória**.
- **Usabilidade:** máscaras dinâmicas em tempo real (CPF, celular, CEP, data e código do pet), tema claro/escuro e suporte a idiomas (**PT-BR / EN-US**).

## Telas do Sistema

### Tela de Login (`ADM` / `OPER`)
![Tela de Login](assets/tela_login.png)

### Relatório Clínico e Exportação em PDF (Perfil `ADM`)
![Relatório Clínico - Perfil ADM](assets/tela_relatorio_adm.png)

### Ajustes de Idioma/Tema e Controle de Acesso (Perfil `OPER`)
*Observe que, no perfil `OPER`, a aba **Modificar/Excluir** fica oculta automaticamente via RBAC.*

![Ajustes e RBAC - Perfil OPER](assets/tela_ajustes_oper.png)

## Dedicatória

![Dedicatória à Maggie](assets/Maggie%20-%20Dedicat%C3%B3ria.png)

## Estrutura do Projeto

```text
.
├── main.py                              # Ponto de entrada da aplicação
├── app.py                               # Interface gráfica Tkinter/ttk e controlador principal (AppPet)
├── database.py                          # Camada SQLite, schema DDL, autenticação e regras de persistência
├── utils.py                             # Constantes, i18n (PT-BR/EN-US), normalização, criptografia e máscaras
├── assets/
│   ├── Maggie - Dedicatória.png         # Imagem exibida na aba Dedicatória do aplicativo
│   ├── tela_login.png                   # Captura da tela de login (documentação)
│   ├── tela_relatorio_adm.png           # Captura do relatório clínico ADM (documentação)
│   └── tela_ajustes_oper.png            # Captura de ajustes/RBAC OPER (documentação)
├── tests/
│   └── test_maggie.py                   # Testes unitários (unittest)
├── requirements.txt                     # Dependências externas (fpdf2 e pillow)
└── .gitignore                           # Exclusões de ambiente, IDE, banco local e PDFs gerados
```

## Requisitos

- **Python 3.12+** (com `tkinter` incluso na instalação padrão)
- **`fpdf2>=2.7.0`**
- **`pillow>=10.0.0`**

## Instalação e Execução

1. Clone o repositório e acesse a pasta do projeto:

```bash
git clone https://github.com/marinaldols/maggie-pet-clinic.git
cd maggie-pet-clinic
```

2. Crie e ative um ambiente virtual (opcional, mas recomendado):

```bash
python -m venv .venv
# Windows (PowerShell):
.\.venv\Scripts\Activate.ps1
# Linux/macOS:
source .venv/bin/activate
```

3. Instale as dependências:

```bash
pip install -r requirements.txt
```

4. Execute o sistema:

```bash
python main.py
```

No primeiro acesso, faça login como `ADM` e escolha a pasta onde o banco de dados local (`maggie_dados/pet_clinic.db`) será armazenado.

## Credenciais de Demonstração (Teste Local do MVP)

> **Aviso:** As credenciais abaixo são geradas automaticamente na criação do banco local **exclusivamente para demonstração e testes do MVP**.

| Perfil | Usuário | Senha | Permissões |
| :--- | :---: | :---: | :--- |
| Administrador | `ADM` | `147` | Acesso completo (incluindo primeiro acesso, edição e exclusão) |
| Operador | `OPER` | `123` | Cadastros, consultas e relatórios (sem aba de manutenção/exclusão) |

## Testes Unitários

Os testes utilizam `unittest` da biblioteca padrão e validam `normalizar_texto`, `aplicar_mascara`, hash de senhas e regras de duplicidade/cascata no SQLite em memória:

```bash
python -m unittest discover -s tests -v
```

## Autor

**Marinaldo Laranjeira de Souza** — [github.com/marinaldols](https://github.com/marinaldols)
