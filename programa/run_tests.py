"""
Roda o compilador em cada .p de codigos/ e confere as saidas.

Layout do projeto:
    Compilador/
      programa/   main.py, lexer.py, Parser.py, ... e este arquivo
      codigos/    programas de teste em P (.p)
      saidas/     criada pelo main.py (uma pasta por programa)

Uso (de qualquer pasta):  python run_tests.py     (codigo de saida 0 = tudo certo)
"""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

SRC = Path(__file__).resolve().parent
ENTRADAS = SRC.parent / "codigos"
SAIDAS = SRC.parent / "saidas"

TODOS_OS_TOKENS = {
    "FUNCTION", "MAIN", "LET", "INT", "FLOAT", "CHAR", "IF", "ELSE", "WHILE",
    "PRINTLN", "RETURN", "LBRACKET", "RBRACKET", "LBRACE", "RBRACE", "ARROW",
    "COLON", "SEMICOLON", "COMMA", "ASSIGN", "EQ", "NE", "GT", "GE", "LT", "LE",
    "PLUS", "MINUS", "MULT", "DIV", "ID", "INT_CONST", "FLOAT_CONST",
    "CHAR_LITERAL", "FMT_STRING",
}

# lex / sint / sem: quantidade EXATA esperada de erros (None = nao confere)
# sint_min: minimo de erros sintaticos (para casos em que a recuperacao gera cascata)
# lex_contem / sint_contem / sem_contem: trechos que devem aparecer no arquivo correspondente
CASOS = {
    # --- exemplos oficiais da especificacao (secao 13 e 7.6)
    "exemplo1_soma": dict(lex=0, sint=0, sem=0),
    "exemplo2_calculadora": dict(lex=0, sint=0, sem=0),
    "exemplo3_while": dict(lex=0, sint=0, sem=0),
    "exemplo_maior": dict(lex=0, sint=0, sem=0),
    "valido": dict(lex=0, sint=0, sem=0),

    # --- lexico: todos os 35 tipos de token (EOF a parte) em um programa valido
    "lexico_tokens": dict(lex=0, sint=0, sem=0),
    "erro_lexico": dict(lex=1, sint=None, sem=None,
        lex_contem=["linha 3, coluna 11", "símbolo inesperado '@'"]),
    "erro_lexico_string_aberta": dict(lex=1, sint=None, sem=None,
        lex_contem=["linha 2, coluna 13", "string de formatação não fechada"]),
    "erro_lexico_char": dict(lex=3, sint=None, sem=None,
        lex_contem=["linha 3, coluna 9", "mais de um caractere", "linha 4, coluna 9",
                    "literal de caractere vazio", "linha 5, coluna 9"]),
    "erro_lexico_numero_simbolo": dict(lex=4, sint=None, sem=None,
        lex_contem=["número float incompleto", "símbolo inesperado '.'",
                    "'!' isolado", "símbolo inesperado '#'"]),

    # --- sintatico
    # a gramatica nao permite inicializacao no let
    "erro_sintatico_inicializacao": dict(lex=0, sint=2, sem=0),
    # println exige a virgula apos a string de formatacao
    "erro_sintatico_println": dict(lex=0, sint=1, sem=0),
    "erro_sintatico_chave": dict(lex=0, sint=1, sem=0,
        sint_contem=["esperado RBRACE, encontrado 'EOF'"]),
    "erro_sintatico_else": dict(lex=0, sint=1, sem=0,
        sint_contem=["apos 'else'"]),
    # Arg da gramatica = ID | const | chamada: expressao como argumento e erro
    "erro_sintatico_arg_expr": dict(lex=0, sint=None, sint_min=1, sem=0),
    # Programa -> Funcao FuncaoSeq: exige ao menos uma funcao
    "erro_sintatico_programa_vazio": dict(lex=0, sint=1, sem=0,
        sint_contem=["programa vazio"]),

    # --- semantico
    "erro_redeclaracao": dict(lex=0, sint=0, sem=4, sem_contem=[
        "'n' redeclarado", "'a' redeclarado", "'b' redeclarado",
        "funcao 'dobra' redeclarada"]),
    "erro_nao_declarada": dict(lex=0, sint=0, sem=4, sem_contem=[
        "variavel 'b' nao declarada", "variavel 'c' nao declarada",
        "variavel 'd' nao declarada", "variavel 'e' nao declarada"]),
    "erro_uso_antes_declaracao": dict(lex=0, sint=0, sem=1, sem_contem=[
        "variavel 'b' usada antes de ser declarada"]),
    "erro_tipos_expressoes": dict(lex=0, sint=0, sem=5, sem_contem=[
        "'+': int e float", "'*': int e char", "'/': float e int",
        "'<': char e int", "'*': int e float"]),
    "erro_tipos_comandos": dict(lex=0, sint=0, sem=11, sem_contem=[
        "return incompativel: funcao retorna char, expressao e int",
        "funcao sem tipo de retorno nao pode retornar valor",
        "'i' e int, expressao e float",
        "'f' e float, expressao e char",
        "'c' e char, expressao e int",
        "'k' e int, expressao e float",
        "condicao do 'if'", "condicao do 'while'",
        "argumento 2 da chamada de 'soma': esperado int, encontrado float",
        "chamada de 'soma' com 1 argumento(s), esperado 2",
        "return incompativel: funcao retorna int, expressao e float"]),
    "erro_funcoes": dict(lex=0, sint=0, sem=4, sem_contem=[
        "funcao 'naoexiste' nao definida",
        "funcao 'log' nao retorna valor e foi usada em expressao",
        "chamada de 'soma' com 3 argumento(s), esperado 2",
        "chamada de 'log' com 2 argumento(s), esperado 1"]),
    # chamada de funcao definida depois do ponto de uso
    "chamada_futura": dict(lex=0, sint=0, sem=0),
    # redeclaracao (achada no parse) continua sendo reportada mesmo com erro sintatico
    "erro_redecl_e_sintatico": dict(lex=0, sint=1, sem=1,
        sem_contem=["'a' redeclarado"]),
}


def ler(caminho: Path) -> str:
    return caminho.read_text(encoding="utf-8") if caminho.exists() else ""


def conta_lexicos(txt: str) -> int:
    return sum(1 for l in txt.splitlines() if l.startswith("Erro léxico"))


def conta_sintaticos(txt: str) -> int:
    return sum(1 for l in txt.splitlines() if l.startswith("Erro sintatico"))


def conta_semanticos(txt: str) -> int:
    return sum(1 for l in txt.splitlines() if l.startswith("Erro semantico"))


def roda(nome: str) -> list[str]:
    falhas = []
    arquivo = ENTRADAS / f"{nome}.p"
    proc = subprocess.run([sys.executable, "main.py", str(arquivo)],
                          cwd=SRC, capture_output=True, text=True)
    if proc.returncode != 0:
        return [f"main.py terminou com codigo {proc.returncode}:\n{proc.stderr}"]

    saida = SAIDAS / nome
    lex = ler(saida / "saida_lexica.txt")
    sint = ler(saida / "saida_erros_sintaticos.txt")
    sem = ler(saida / "saida_erros_semanticos.txt")
    esperado = CASOS[nome]
    n_lex, n_sint, n_sem = conta_lexicos(lex), conta_sintaticos(sint), conta_semanticos(sem)

    for rotulo, obtido, chave in (("lexicos", n_lex, "lex"),
                                  ("sintaticos", n_sint, "sint"),
                                  ("semanticos", n_sem, "sem")):
        if esperado[chave] is not None and obtido != esperado[chave]:
            falhas.append(f"erros {rotulo}: esperado {esperado[chave]}, obtido {obtido}")
    if n_sint < esperado.get("sint_min", 0):
        falhas.append(f"erros sintaticos: esperado ao menos {esperado['sint_min']}, obtido {n_sint}")

    for chave, texto, rotulo in (("lex_contem", lex, "lexico"),
                                 ("sint_contem", sint, "sintatico"),
                                 ("sem_contem", sem, "semantico")):
        for trecho in esperado.get(chave, []):
            if trecho not in texto:
                falhas.append(f"faltou no relatorio {rotulo}: {trecho!r}")

    # --- checagens genericas
    if re.search(r"coluna -\d", lex):
        falhas.append("erro lexico com coluna negativa")
    if n_lex or n_sint:
        if "ignorada" not in sem:
            falhas.append("com erros lexicos/sintaticos o relatorio semantico deveria avisar que foi ignorado")
        if "concluida sem erros" in sem:
            falhas.append("relatorio semantico diz 'concluida sem erros' mesmo tendo sido ignorado")
    elif "ignorada" in sem:
        falhas.append("analise semantica marcada como ignorada sem erros lexicos/sintaticos")
    for arq in ("saida_asa.json", "saida_asa.txt", "saida_tabela_simbolos.txt"):
        if not (saida / arq).exists():
            falhas.append(f"arquivo {arq} nao foi gerado")

    # --- checagens especificas
    if nome == "lexico_tokens":
        achados = set(re.findall(r"tipo='([A-Z_]+)'", lex))
        faltando = TODOS_OS_TOKENS - achados
        if faltando:
            falhas.append(f"tokens nao exercitados: {sorted(faltando)}")

    if nome in ("exemplo_maior", "chamada_futura"):
        linhas = ler(saida / "saida_tabela_simbolos.txt").splitlines()
        callee = "maior" if nome == "exemplo_maior" else "dobro"
        n_args = "num_args=2" if nome == "exemplo_maior" else "num_args=1"
        if not any(l.startswith(callee) and "DATA_INT" in l and n_args in l for l in linhas):
            falhas.append(f"tabela de main: '{callee}' deveria ter DATA_INT e FunctionRegister com {n_args}")
    if nome == "exemplo_maior":
        tabela = ler(saida / "saida_tabela_simbolos.txt")
        if not any(l.startswith("println") and "DATA_VOID" in l for l in tabela.splitlines()):
            falhas.append("tabela de main sem println (DATA_VOID)")
        if "args=['x', 'y']" not in tabela:
            falhas.append("FunctionRegister de 'maior' sem args [x, y]")

    if nome == "valido":
        if '"data_type"' not in ler(saida / "saida_asa.json"):
            falhas.append("saida_asa.json sem data_type (tipos nao anotados na ASA)")
        tabela = ler(saida / "saida_tabela_simbolos.txt")
        for f in ("soma", "media", "mostra", "main"):
            if f"Tabela de Simbolos da Funcao: {f}" not in tabela:
                falhas.append(f"sem tabela de simbolos da funcao {f}")
    return falhas


def testa_execucao_de_outro_diretorio() -> list[str]:
    """main.py deve gravar em Compilador/saidas mesmo chamado de outro diretorio."""
    falhas = []
    with tempfile.TemporaryDirectory() as tmp:
        cwd = Path(tmp) / "sub"
        cwd.mkdir()
        alvo = SAIDAS / "exemplo3_while" / "saida_lexica.txt"
        alvo.unlink(missing_ok=True)
        proc = subprocess.run([sys.executable, str(SRC / "main.py"),
                               str(ENTRADAS / "exemplo3_while.p")],
                              cwd=cwd, capture_output=True, text=True)
        if proc.returncode != 0:
            falhas.append(f"main.py falhou fora de programa/: {proc.stderr}")
        if not alvo.exists():
            falhas.append("saida nao foi gravada em Compilador/saidas")
        if (Path(tmp) / "saidas").exists():
            falhas.append("saidas/ foi criada relativa ao diretorio atual")
    return falhas


def main() -> int:
    total_falhas = 0
    for nome in CASOS:
        falhas = roda(nome)
        print(f"[{'OK ' if not falhas else 'FALHOU'}] {nome}")
        for f in falhas:
            print(f"      - {f}")
        total_falhas += bool(falhas)

    falhas = testa_execucao_de_outro_diretorio()
    print(f"[{'OK ' if not falhas else 'FALHOU'}] execucao a partir de outro diretorio")
    for f in falhas:
        print(f"      - {f}")
    total_falhas += bool(falhas)

    total = len(CASOS) + 1
    print(f"\n{total - total_falhas}/{total} casos passaram")

    sem_caso = sorted(p.stem for p in ENTRADAS.glob("*.p") if p.stem not in CASOS)
    if sem_caso:
        print(f"aviso: .p sem caso de teste: {sem_caso}")
    return 1 if total_falhas else 0


if __name__ == "__main__":
    sys.exit(main())
