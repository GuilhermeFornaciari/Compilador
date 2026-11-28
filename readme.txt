# Compilador (front-end) da Linguagem P

Analise lexica, sintatica, tabelas de simbolos, ASAs e analise semantica,
em Python, sem dependencias externas.

## Instalacao (EndeavourOS / Arch Linux)

Requer Python 3.9 ou superior (usa apenas a biblioteca padrao):

    sudo pacman -S python
    python --version

Nao ha pacotes pip para instalar: `requirements.txt` existe apenas para
documentar que o projeto nao tem dependencias externas.

## Estrutura

    programa/        codigo-fonte do compilador e run_tests.py
      lexer.py         analisador lexico (AFD em tabela)
      Parser.py        analisador sintatico (descida recursiva) + tabela de simbolos + ASA
      ASA.py           nos da ASA
      tabela_simbolos.py   SymbolTable, SymbolRecord, FunctionRegister, DataTypes
      semantica.py     verificacao de tipos por caminhamento na ASA
      main.py          integra as fases e grava as saidas
      run_tests.py     suite de testes
    codigos/         programas de teste em P (.p)
    saidas/          saidas geradas para cada teste (uma pasta por programa)
    AFD lexer.png    diagrama do AFD do analisador lexico

## Execucao

Pode ser executado de qualquer pasta; as saidas sempre vao para
`Compilador/saidas/<nome-do-arquivo>/`:

    python programa/main.py codigos/exemplo1_soma.p

Arquivos gerados em `saidas/<nome>/`:

| Arquivo | Conteudo |
|---|---|
| `saida_lexica.txt` | vetor de tokens (lexema, tipo, linha, coluna) e erros lexicos |
| `saida_erros_sintaticos.txt` | erros sintaticos |
| `saida_tabela_simbolos.txt` | tabela de simbolos de cada funcao (com FunctionRegister e ret_type) |
| `saida_erros_semanticos.txt` | redeclaradas, nao declaradas, incompatibilidade de tipos |
| `saida_asa.json` | ASA de cada funcao, em JSON hierarquico, com `data_type` |
| `saida_asa.txt` | a mesma ASA, como arvore indentada para leitura |

Com erros lexicos ou sintaticos a ASA pode estar incompleta; nesse caso a
verificacao de tipos/declaracoes e ignorada e o relatorio semantico avisa
isso. Redeclaracoes (detectadas durante o parse) continuam sendo listadas.

## Testes

    python programa/run_tests.py

O script roda todos os `.p` de `codigos/`, confere a quantidade e o texto dos
erros esperados (inclusive linha/coluna dos erros lexicos) e algumas
propriedades gerais (coluna nunca negativa, relatorio semantico coerente,
arquivos de saida gerados, execucao a partir de outro diretorio). O codigo
de saida e 0 quando tudo passa.

| Grupo | Programas |
|---|---|
| Exemplos da especificacao (secao 13 e 7.6) | `exemplo1_soma`, `exemplo2_calculadora`, `exemplo3_while`, `exemplo_maior` |
| Programa valido geral (parametros, call_refs, ASA) | `valido`, `chamada_futura` |
| Lexico: os 35 tipos de token | `lexico_tokens` (o teste confere que todos aparecem) |
| Erros lexicos | `erro_lexico`, `erro_lexico_string_aberta`, `erro_lexico_char`, `erro_lexico_numero_simbolo` |
| Erros sintaticos | `erro_sintatico_inicializacao`, `erro_sintatico_println`, `erro_sintatico_chave`, `erro_sintatico_else`, `erro_sintatico_arg_expr`, `erro_sintatico_programa_vazio` |
| Erros semanticos | `erro_redeclaracao`, `erro_nao_declarada`, `erro_uso_antes_declaracao`, `erro_tipos_expressoes`, `erro_tipos_comandos`, `erro_funcoes`, `erro_redecl_e_sintatico` |

## Analisador lexico: AFD

O lexer e guiado pela tabela `Lexer.ESTADOS` (estado, classe do caractere) -> proximo
estado, que implementa o diagrama de `AFD lexer.png`. Um lexema termina quando nao
ha transicao (maior casamento); se o estado onde o AFD parou e final o token e
aceito, senao o lexema vira erro lexico.

Estados do diagrama: `inicio`, um estado final por token (ex.: `ID`, `INT_CONST`,
`GE`), `dot` (apos `1.`), `exclamation` (apos `!`), `asp1`/`char1` (literal de
caractere) e `asp2`/`meio_string` (string). O estado ID so decide palavra
reservada na aceitacao (consulta a tabela de palavras reservadas).

Estados de erro, adicionados so para dar mensagens melhores (nao aceitam):
`char_vazio` (`''`), `char_longo`/`char_longo_fim` (`'ab'`), `string_vazia` (`""`).

Decisoes lexicas: literais de caractere e strings nao atravessam quebra de linha
(literal aberto gera erro na linha/coluna onde abriu); `1abc` vira INT_CONST + ID
(maior casamento, sem erro); numeros em notacao cientifica nao sao aceitos.

## Decisoes e limites (conforme a gramatica da especificacao)

- `Arg -> ID ChamadaFuncao | INT_CONST | FLOAT_CONST | CHAR_LITERAL`: argumentos de
  chamada e de `println` NAO aceitam expressoes (`f(a+1)` e `println("{}", a+1)` sao
  erros sintaticos); chame antes em uma variavel.
- `Programa -> Funcao FuncaoSeq`: arquivo sem nenhuma funcao e erro sintatico.
- `main` e `println` sao palavras reservadas; `main(...)` nao pode ser chamada.
- Condicao de `if`/`while` deve ser `int` (resultado de relacionais ou variavel int).
- A string de formatacao nao e validada (nem `{}` nem `%d`); a quantidade de `{}`
  nao e comparada com a de argumentos.
- O parser usa laços para as recursoes a direita da gramatica (ExprOpc, AdicaoOpc,
  TermoOpc, ListaParams2, ListaArgs2, VarList2, FuncaoSeq, Sequencia); sao
  equivalentes as producoes originais e os comentarios do codigo indicam qual
  producao cada funcao implementa.
- Recuperacao de erro simples: um erro pode gerar mais de uma mensagem em cascata.
