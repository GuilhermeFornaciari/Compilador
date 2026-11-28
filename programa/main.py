import sys
import os
import json
from pathlib import Path
from lexer import Lexer
from Parser import Parser
from semantica import SemanticAnalyzer


PASTA_SAIDAS = Path(__file__).resolve().parent.parent / "saidas"


def tipo_str(t) -> str:
    return t.name if hasattr(t, "name") else str(t)


def ast_to_dict(node):
    if node is None:
        return None

    result = {"node_type": node.node_type}
    if node.op:
        result["op"] = node.op
    if node.data_type:
        result["data_type"] = tipo_str(node.data_type)
    if getattr(node, "line", None) is not None:
        result["line"] = node.line
    if hasattr(node, "children") and node.children:
        result["children"] = [ast_to_dict(c) for c in node.children]
    return result


def ast_to_tree(node, prefixo: str = "", ultimo: bool = True, raiz: bool = True) -> str:
    """Arvore indentada: mostra quem e filho de quem."""
    rotulo = node.node_type
    if node.op:
        rotulo += f" [{node.op}]"
    if node.data_type:
        rotulo += f" : {tipo_str(node.data_type)}"

    if raiz:
        linhas = [rotulo]
        novo_prefixo = ""
    else:
        linhas = [prefixo + ("└── " if ultimo else "├── ") + rotulo]
        novo_prefixo = prefixo + ("    " if ultimo else "│   ")

    for i, filho in enumerate(node.children):
        linhas.append(ast_to_tree(filho, novo_prefixo, i == len(node.children) - 1, False))
    return "\n".join(linhas)


def secao(titulo: str) -> str:
    barra = "=" * 80
    return f"\n{barra}\n{titulo}\n{barra}"


def emite(caminho: str, texto: str):
    """Grava o texto no arquivo de saida e tambem o imprime na tela."""
    with open(caminho, "w", encoding="utf-8") as f:
        f.write(texto if texto.endswith("\n") else texto + "\n")
    print(texto)


def main():
    if len(sys.argv) < 2:
        print("Uso incorreto.")
        print("Execute da seguinte forma: python main.py <caminho_do_arquivo_codigo.p>")
        return 1

    input_file = sys.argv[1]
    print(f"Iniciando a compilacao do arquivo: {input_file}")

    base_name = os.path.splitext(os.path.basename(input_file))[0]
    # saidas/ fica ao lado de programa/, independente do diretorio de onde o main.py e chamado
    output_dir = str(PASTA_SAIDAS / base_name)
    os.makedirs(output_dir, exist_ok=True)

    # FASE 1: ANALISE LEXICA
    try:
        lexer = Lexer.from_file(input_file)
    except FileNotFoundError:
        print(f"Erro: O arquivo '{input_file}' nao foi encontrado.")
        return 1

    tokens, erros_lexicos = lexer.tokenize()

    texto = [secao("ANALISE LEXICA"), "--- TOKENS RECONHECIDOS ---"]
    texto += [str(t) for t in tokens]
    if erros_lexicos:
        texto += ["", "--- ERROS LEXICOS ---"] + erros_lexicos
    else:
        texto += ["", "Nenhum erro lexico."]
    emite(os.path.join(output_dir, "saida_lexica.txt"), "\n".join(texto))

    # FASE 2: ANALISE SINTATICA, TABELAS E ASAs
    parser = Parser(tokens)
    parser.parse_program()

    texto = [secao("ANALISE SINTATICA")]
    if parser.syntactic_errors:
        texto.append("--- ERROS SINTATICOS ---")
        texto += parser.syntactic_errors
    else:
        texto.append("Analise sintatica concluida sem erros.")
    emite(os.path.join(output_dir, "saida_erros_sintaticos.txt"), "\n".join(texto))

    # TABELAS DE SIMBOLOS (uma por funcao)
    texto = [secao("TABELAS DE SIMBOLOS")]
    for func_name, tabela in parser.global_table.items():
        texto.append(f"\nTabela de Simbolos da Funcao: {func_name}")
        texto.append(f"Tipo de retorno: {tipo_str(tabela.ret_type)}")
        texto.append("-" * 80)
        texto.append(f"{'NOME':<15} | {'TIPO (DataTypes)':<20} | {'EH PARAM?':<10} | "
                     f"{'POSICAO':<10} | CHAMADAS DE FUNCAO")
        texto.append("-" * 80)
        for record in tabela.symbols.values():
            chamadas = [f"{c.name}(num_args={c.num_args}, args={c.args})"
                        for c in record.call_refs]
            texto.append(f"{record.name:<15} | {tipo_str(record.datatype):<20} | "
                         f"{str(record.is_param):<10} | {record.pos_param:<10} | {chamadas}")
    emite(os.path.join(output_dir, "saida_tabela_simbolos.txt"), "\n".join(texto))

    # FASE 3: ANALISE SEMANTICA (caminhamento nas ASAs)
    # Com erros lexicos/sintaticos a ASA pode estar incompleta; a verificacao de
    # tipos e ignorada. Redeclaracoes (detectadas durante o parse) continuam valendo.
    erros_sem = list(parser.semantic_errors)
    ignorada = bool(erros_lexicos or parser.syntactic_errors)
    if not ignorada:
        erros_sem += SemanticAnalyzer(parser.global_asa, parser.global_table).analyze()

    texto = [secao("ANALISE SEMANTICA")]
    if erros_sem:
        texto.append("--- ERROS SEMANTICOS ---")
        texto += erros_sem
    elif not ignorada:
        texto.append("Analise semantica concluida sem erros.")
    if ignorada:
        origem = "lexicos e sintaticos" if (erros_lexicos and parser.syntactic_errors) \
            else ("lexicos" if erros_lexicos else "sintaticos")
        texto.append(f"Analise semantica de tipos e declaracoes ignorada: existem erros {origem}.")
    emite(os.path.join(output_dir, "saida_erros_semanticos.txt"), "\n".join(texto))

    # ASAs (apos a semantica, para ja conter o data_type de cada no)
    texto = [secao("ARVORES DE SINTAXE ABSTRATA (ASA)")]
    for func_name, ast_node in parser.global_asa.items():
        texto.append(f"\nASA da funcao: {func_name}")
        texto.append(ast_to_tree(ast_node))
    print("\n".join(texto))

    asa_dict = {name: ast_to_dict(node) for name, node in parser.global_asa.items()}
    with open(os.path.join(output_dir, "saida_asa.json"), "w", encoding="utf-8") as f:
        json.dump(asa_dict, f, indent=4, ensure_ascii=False)
    with open(os.path.join(output_dir, "saida_asa.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(texto) + "\n")

    print(f"\nSaidas tambem gravadas em: {output_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())