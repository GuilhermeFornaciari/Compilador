"""
Roda o compilador em cada .p desta pasta e confere as saidas.

Layout esperado:
    projeto/
      src/      (main.py, lexer.py, Parser.py, ...)
      testes/   (este arquivo e os .p)
      saidas/   (criada pelo main.py)

Uso (de qualquer pasta):  python run_tests.py
Outro local do codigo:    P_SRC=/caminho/para/src python run_tests.py
"""
import os
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
ENTRADAS = Path(os.environ.get("P_SRC", AQUI.parent / "codigos"))
SRC = Path(os.environ.get("P_SRC", AQUI.parent / "programa"))
SAIDAS = SRC.parent / "saidas"

# lex/sint/sem: quantidade esperada de erros (None = nao confere)
# contem: trechos que devem aparecer nos erros semanticos
CASOS = {
    # exemplos oficiais da especificacao (secao 13 e 7.6)
    "exemplo1_soma": dict(lex=0, sint=0, sem=0, contem=[]),
    "exemplo2_calculadora": dict(lex=0, sint=0, sem=0, contem=[]),
    "exemplo3_while": dict(lex=0, sint=0, sem=0, contem=[]),
    "exemplo_maior": dict(lex=0, sint=0, sem=0, contem=[]),
    "valido": dict(lex=0, sint=0, sem=0, contem=[]),
    "erro_redeclaracao": dict(lex=0, sint=0, sem=4, contem=[
        "'n' redeclarado", "'a' redeclarado", "'b' redeclarado",
        "funcao 'dobra' redeclarada",
    ]),
    "erro_nao_declarada": dict(lex=0, sint=0, sem=4, contem=[
        "variavel 'b' nao declarada", "variavel 'c' nao declarada",
        "variavel 'd' nao declarada", "variavel 'e' nao declarada",
    ]),
    "erro_uso_antes_declaracao": dict(lex=0, sint=0, sem=1, contem=[
        "variavel 'b' usada antes de ser declarada",
    ]),
    "erro_tipos_expressoes": dict(lex=0, sint=0, sem=5, contem=[
        "'+': int e float", "'*': int e char", "'/': float e int",
        "'<': char e int", "'*': int e float",
    ]),
    "erro_tipos_comandos": dict(lex=0, sint=0, sem=11, contem=[
        "return incompativel: funcao retorna char, expressao e int",
        "funcao sem tipo de retorno nao pode retornar valor",
        "'i' e int, expressao e float",
        "'f' e float, expressao e char",
        "'c' e char, expressao e int",
        "'k' e int, expressao e float",
        "condicao do 'if'", "condicao do 'while'",
        "argumento 2 da chamada de 'soma': esperado int, encontrado float",
        "chamada de 'soma' com 1 argumento(s), esperado 2",
        "return incompativel: funcao retorna int, expressao e float",
    ]),
    "erro_funcoes": dict(lex=0, sint=0, sem=4, contem=[
        "funcao 'naoexiste' nao definida",
        "funcao 'log' nao retorna valor e foi usada em expressao",
        "chamada de 'soma' com 3 argumento(s), esperado 2",
        "chamada de 'log' com 2 argumento(s), esperado 1",
    ]),
    # a gramatica nao permite inicializacao no let
    "erro_sintatico_inicializacao": dict(lex=0, sint=2, sem=0, contem=[]),
    # println exige a virgula apos a string de formatacao
    "erro_sintatico_println": dict(lex=0, sint=1, sem=0, contem=[]),
    "erro_lexico": dict(lex=1, sint=None, sem=None, contem=[]),
}


def ler(caminho: Path) -> str:
    return caminho.read_text(encoding="utf-8") if caminho.exists() else ""


def conta_lexicos(txt: str) -> int:
    if "--- ERROS LEXICOS ---" not in txt:
        return 0
    resto = txt.split("--- ERROS LEXICOS ---", 1)[1]
    return sum(1 for l in resto.splitlines() if l.strip())


def conta_sintaticos(txt: str) -> int:
    return sum(1 for l in txt.splitlines() if l.startswith("Erro") or l.startswith("Comando"))


def conta_semanticos(txt: str) -> int:
    return sum(1 for l in txt.splitlines() if l.startswith("Erro semantico"))


def roda(nome: str) -> list[str]:
    falhas = []
    arquivo = ENTRADAS / f"{nome}.p"
    proc = subprocess.run(
        [sys.executable, "main.py", str(arquivo)],
        cwd=SRC, capture_output=True, text=True,
    )
    if proc.returncode != 0:
        return [f"main.py terminou com codigo {proc.returncode}:\n{proc.stderr}"]

    saida = SAIDAS / nome
    lex = ler(saida / "saida_lexica.txt")
    sint = ler(saida / "saida_erros_sintaticos.txt")
    sem = ler(saida / "saida_erros_semanticos.txt")
    esperado = CASOS[nome]

    for rotulo, obtido, chave in (
        ("lexicos", conta_lexicos(lex), "lex"),
        ("sintaticos", conta_sintaticos(sint), "sint"),
        ("semanticos", conta_semanticos(sem), "sem"),
    ):
        if esperado[chave] is not None and obtido != esperado[chave]:
            falhas.append(f"erros {rotulo}: esperado {esperado[chave]}, obtido {obtido}")

    for trecho in esperado["contem"]:
        if trecho not in sem:
            falhas.append(f"faltou no relatorio semantico: {trecho!r}")

    if nome == "exemplo_maior":
        tabela = ler(saida / "saida_tabela_simbolos.txt")
        linhas = tabela.splitlines()
        if not any(l.startswith("println") and "DATA_VOID" in l for l in linhas):
            falhas.append("tabela de main sem println (DATA_VOID)")
        if not any(l.startswith("maior") and "DATA_INT" in l and "num_args=2" in l
                   for l in linhas):
            falhas.append("tabela de main: 'maior' deveria ter DATA_INT e FunctionRegister com 2 args")
        if "args=['x', 'y']" not in tabela:
            falhas.append("FunctionRegister de 'maior' sem args [x, y]")

    if nome == "valido":
        asa = ler(saida / "saida_asa.json")
        if '"data_type"' not in asa:
            falhas.append("saida_asa.json sem data_type (tipos nao anotados na ASA)")
        tabela = ler(saida / "saida_tabela_simbolos.txt")
        for f in ("soma", "media", "mostra", "main"):
            if f"Tabela de Simbolos da Funcao: {f}" not in tabela:
                falhas.append(f"sem tabela de simbolos da funcao {f}")
    return falhas


def main() -> int:
    total_falhas = 0
    for nome in CASOS:
        falhas = roda(nome)
        print(f"[{'OK ' if not falhas else 'FALHOU'}] {nome}")
        for f in falhas:
            print(f"      - {f}")
        total_falhas += bool(falhas)
    print(f"\n{len(CASOS) - total_falhas}/{len(CASOS)} casos passaram")
    return 1 if total_falhas else 0


if __name__ == "__main__":
    sys.exit(main())
