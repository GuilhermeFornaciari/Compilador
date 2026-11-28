# Compilador (front-end) da Linguagem P

Analise lexica, sintatica, tabelas de simbolos, ASAs e analise semantica,
em Python, sem dependencias externas.

## Instalacao (EndeavourOS / Arch Linux)

Requer Python 3.9 ou superior (usa apenas a biblioteca padrao):

    sudo pacman -S python
    python --version

Nao ha pacotes pip para instalar (`requirements.txt` vazio).

## Estrutura

    programa/      codigo-fonte do compilador
    codigos/   programas de teste em P (.p)
    saidas/   saidas geradas para cada teste (uma pasta por programa)

## Execucao

Execute de dentro da pasta `programa` (as saidas vao para `../saidas/<nome>/`):

    python main.py ../codigos/exemplo1_soma.p

Arquivos gerados em `saidas/<nome>/`:

| Arquivo | Conteudo |
|---|---|
| `saida_lexica.txt` | tokens reconhecidos e erros lexicos |
| `saida_erros_sintaticos.txt` | erros sintaticos |
| `saida_tabela_simbolos.txt` | tabela de simbolos de cada funcao (com FunctionRegister) |
| `saida_erros_semanticos.txt` | redeclaradas, nao declaradas, incompatibilidade de tipos |
| `saida_asa.json` | ASA de cada funcao, em JSON hierarquico, com `data_type` |

A analise semantica e pulada quando ha erros sintaticos.

## Testes
    python programa/run_tests.py

O script roda todos os `.p` de `codigos/` e confere a quantidade e o texto dos erros
esperados. Inclui os três exemplos do PDF de especificacao e o exemplo da
secao 7.6, além de um caso para cada erro léxico, sintático e semântico.