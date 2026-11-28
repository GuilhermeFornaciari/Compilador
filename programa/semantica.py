from ASA import AstNode
from tabela_simbolos import DataTypes, SymbolTable

NOMES_TIPOS = {
    DataTypes.DATA_INT: "int",
    DataTypes.DATA_FLOAT: "float",
    DataTypes.DATA_CHAR: "char",
    DataTypes.DATA_VOID: "void",
    DataTypes.DATA_ERROR: "erro",
}


def nome_tipo(t: DataTypes) -> str:
    return NOMES_TIPOS.get(t, str(t))


class SemanticAnalyzer:
    """
    Caminha em cada ASA (uma por funcao) aplicando o metodo visit_<node_type>
    correspondente a cada tipo de no. Cada visit_* retorna o DataTypes do no
    (ou None para comandos) e tambem preenche node.data_type.

    DATA_ERROR funciona como "tipo ja invalido": quando um operando ja gerou
    erro, o erro nao e reportado de novo (evita cascata de mensagens).
    """

    def __init__(self, global_asa: dict, global_table: dict):
        self.global_asa = global_asa
        self.global_table = global_table
        self.errors: list[str] = []
        self.table: SymbolTable = SymbolTable("", DataTypes.DATA_VOID)  # tabela da funcao atual
        self.func_name = None
        self.line = None         # linha do comando sendo analisado

    # ------------------------------------------------------------------ infra
    def error(self, msg: str):
        loc = f"linha {self.line}" if self.line else "linha desconhecida"
        self.errors.append(
            f"Erro semantico na {loc} (funcao '{self.func_name}'): {msg}"
        )

    def analyze(self) -> list[str]:
        for name, root in self.global_asa.items():
            self.func_name = name
            self.table = self.global_table[name]
            self.line = None
            self.visit(root)
        return self.errors

    def visit(self, node: AstNode):
        anterior = self.line
        if getattr(node, "line", None) is not None:
            self.line = node.line

        metodo = getattr(self, f"visit_{node.node_type}", None)
        if metodo is None:
            raise NotImplementedError(f"Sem visitador para o no {node.node_type}")
        tipo = metodo(node)

        if tipo is not None:
            node.data_type = tipo
        self.line = anterior
        return tipo

    def expr(self, node: AstNode) -> DataTypes:
        """Visita uma expressao; void nao e valor valido em expressao."""
        tipo = self.visit(node)
        if tipo == DataTypes.DATA_VOID:
            self.error(f"funcao '{node.op}' nao retorna valor e foi usada em expressao")
            node.data_type = DataTypes.DATA_ERROR
            return DataTypes.DATA_ERROR
        return tipo

    # -------------------------------------------------- estrutura e controle
    def visit_FunctionNode(self, node):
        for filho in node.children:
            self.visit(filho)

    def visit_Bloco(self, node):
        for comando in node.children:
            self.visit(comando)

    def _checa_condicao(self, cond: AstNode, comando: str):
        tipo = self.expr(cond)
        if tipo not in (DataTypes.DATA_ERROR, DataTypes.DATA_INT):
            self.error(
                f"condicao do '{comando}' deve ser inteira (resultado de relacao), "
                f"encontrado {nome_tipo(tipo)}"
            )

    def visit_IfNode(self, node):
        self._checa_condicao(node.children[0], "if")
        self.visit(node.children[1])
        if node.num_children == 3:
            self.visit(node.children[2])

    def visit_WhileNode(self, node):
        self._checa_condicao(node.children[0], "while")
        self.visit(node.children[1])

    def visit_ReturnNode(self, node):
        tipo = self.expr(node.children[0])
        esperado = self.table.ret_type
        if tipo == DataTypes.DATA_ERROR:
            return
        if esperado == DataTypes.DATA_VOID:
            self.error("funcao sem tipo de retorno nao pode retornar valor")
        elif tipo != esperado:
            self.error(
                f"return incompativel: funcao retorna {nome_tipo(esperado)}, "
                f"expressao e {nome_tipo(tipo)}"
            )

    # --------------------------------------------------- operacoes e comandos
    def visit_AssignNode(self, node):
        id_node, expr_node = node.children
        t_var = self.visit(id_node)
        t_expr = self.expr(expr_node)

        if DataTypes.DATA_ERROR in (t_var, t_expr):
            return DataTypes.DATA_ERROR
        if t_var != t_expr:
            self.error(
                f"atribuicao incompativel: '{id_node.op}' e {nome_tipo(t_var)}, "
                f"expressao e {nome_tipo(t_expr)}"
            )
            return DataTypes.DATA_ERROR
        return t_var

    def _binario(self, node, resultado_relacional: bool):
        esq = self.expr(node.children[0])
        dir_ = self.expr(node.children[1])

        if DataTypes.DATA_ERROR in (esq, dir_):
            return DataTypes.DATA_ERROR
        if esq != dir_:
            self.error(
                f"operandos incompativeis em '{node.op}': "
                f"{nome_tipo(esq)} e {nome_tipo(dir_)}"
            )
            return DataTypes.DATA_ERROR
        return DataTypes.DATA_INT if resultado_relacional else esq

    def visit_AritOp(self, node):
        return self._binario(node, resultado_relacional=False)

    def visit_RelOp(self, node):
        return self._binario(node, resultado_relacional=True)

    def visit_PrintNode(self, node):
        # apenas valida cada argumento (declarado, tipos coerentes)
        for arg in node.children:
            self.expr(arg)

    def visit_CallNode(self, node):
        tipos_args = [self.expr(a) for a in node.children]
        callee = self.global_table.get(node.op)

        if callee is None:
            self.error(f"funcao '{node.op}' nao definida")
            return DataTypes.DATA_ERROR

        params = sorted(
            (s for s in callee.symbols.values() if s.is_param),
            key=lambda s: s.pos_param,
        )
        if len(params) != len(tipos_args):
            self.error(
                f"chamada de '{node.op}' com {len(tipos_args)} argumento(s), "
                f"esperado {len(params)}"
            )
        else:
            for i, (p, t) in enumerate(zip(params, tipos_args), start=1):
                if t != DataTypes.DATA_ERROR and t != p.datatype:
                    self.error(
                        f"argumento {i} da chamada de '{node.op}': esperado "
                        f"{nome_tipo(p.datatype)}, encontrado {nome_tipo(t)}"
                    )
        return callee.ret_type

    # --------------------------------------------------------------- folhas
    def visit_IdNode(self, node):
        registro = self.table.symbols.get(node.op)
        if registro is None or registro.is_function:
            self.error(f"variavel '{node.op}' nao declarada")
            return DataTypes.DATA_ERROR
        # "todas as variaveis devem ser declaradas antes do uso"
        if node.tok_index is not None and node.tok_index < registro.decl_pos:
            self.error(f"variavel '{node.op}' usada antes de ser declarada")
            return DataTypes.DATA_ERROR
        return registro.datatype

    def visit_IntconstNode(self, node):
        return DataTypes.DATA_INT

    def visit_FloatconstNode(self, node):
        return DataTypes.DATA_FLOAT

    def visit_CharconstNode(self, node):
        return DataTypes.DATA_CHAR
