from lexer import Token
from tabela_simbolos import *
from ASA import *

# tokens que nao devem ser "engolidos" na recuperacao de erro
SINCRONIZACAO = ("SEMICOLON", "RBRACKET", "RBRACE", "COMMA", "EOF")
# tokens que iniciam um Arg da gramatica: ID ChamadaFuncao | consts
INICIO_ARG = ("ID", "INT_CONST", "FLOAT_CONST", "CHAR_LITERAL")


class Parser:
    def __init__(self, tokens: list[Token]):
        self.tokens = tokens
        self.pos = 0
        self.syntactic_errors = []
        self.semantic_errors = []   # erros detectados durante o parse (redeclaracoes)

        self.global_asa = {}        # nome da funcao -> FunctionNode
        self.global_table = {}      # nome da funcao -> SymbolTable
        self.current_table: SymbolTable = SymbolTable("", DataTypes.DATA_VOID)

    # ------------------------------------------------------------ utilitarios
    def current_token(self) -> Token:
        if self.pos < len(self.tokens):
            return self.tokens[self.pos]
        return self.tokens[-1]

    def consume(self, expected_type: str) -> Token:
        token = self.current_token()
        if token.tipo == expected_type:
            self.pos += 1
            return token
        self.syntactic_errors.append(
            f"Erro sintatico na linha {token.n_linha}: esperado {expected_type}, "
            f"encontrado '{token.lexema or 'EOF'}'"
        )
        return token

    def consume_id_node(self) -> IdNode:
        """Consome um ID e devolve o IdNode (com linha e indice do token)."""
        idx = self.pos
        token = self.consume("ID")
        node = IdNode(token.lexema)
        node.line = token.n_linha
        node.tok_index = idx
        return node

    def declare(self, record: SymbolRecord, line: int):
        """Insere na tabela da funcao atual; reporta redeclaracao."""
        if not self.current_table.insert_symbol(record):
            self.semantic_errors.append(
                f"Erro semantico na linha {line}: '{record.name}' redeclarado "
                f"na funcao '{self.current_table.name}'"
            )

    def parse_type(self) -> DataTypes:
        token = self.current_token()
        if token.tipo in ["INT", "FLOAT", "CHAR"]:
            self.consume(token.tipo)
            return self.map_type(token.tipo)
        self.syntactic_errors.append(
            f"Erro sintatico na linha {token.n_linha}: esperado tipo, "
            f"encontrado '{token.lexema}'"
        )
        if token.tipo not in SINCRONIZACAO and token.tipo != "LBRACE":
            self.pos += 1
        return DataTypes.DATA_ERROR

    def map_type(self, lexeme_type: str) -> DataTypes:
        if lexeme_type == "INT":
            return DataTypes.DATA_INT
        if lexeme_type == "FLOAT":
            return DataTypes.DATA_FLOAT
        if lexeme_type == "CHAR":
            return DataTypes.DATA_CHAR
        return DataTypes.DATA_VOID

    # ------------------------------------------------------ regras da gramatica
    # Programa -> Funcao FuncaoSeq
    def parse_program(self):
        if self.current_token().tipo == "EOF":
            # a gramatica exige ao menos uma funcao
            self.syntactic_errors.append(
                f"Erro sintatico na linha {self.current_token().n_linha}: "
                f"programa vazio, esperado ao menos uma funcao ('fn')")
        while self.current_token().tipo != "EOF":
            if self.current_token().tipo == "FUNCTION":
                self.parse_function()
            else:
                tok = self.current_token()
                self.syntactic_errors.append(
                    f"Erro sintatico na linha {tok.n_linha}: declaracao ou comando "
                    f"fora de funcao ('{tok.lexema}')"
                )
                while self.current_token().tipo not in ["FUNCTION", "EOF"]:
                    if self.current_token().tipo == "SEMICOLON":
                        self.pos += 1
                        break
                    self.pos += 1
        self.resolve_calls()

    def resolve_calls(self):
        """Funcoes chamadas entram na tabela com o tipo de retorno da callee
        (so conhecido depois de ler o programa inteiro)."""
        for table in self.global_table.values():
            for rec in table.symbols.values():
                if not rec.is_function or rec.name == "println":
                    continue
                callee = self.global_table.get(rec.name)
                rec.datatype = callee.ret_type if callee else DataTypes.DATA_ERROR

    # Funcao -> fn NomeFuncao ( ListaParams ) TipoRetornoFuncao Bloco
    def parse_function(self):
        self.consume("FUNCTION")

        token_name = self.current_token()
        if token_name.tipo in ["ID", "MAIN"]:
            function_name = token_name.lexema
            self.consume(token_name.tipo)
        else:
            function_name = f"<invalida@{token_name.n_linha}>"
            self.syntactic_errors.append(
                f"Erro sintatico na linha {token_name.n_linha}: nome de funcao "
                f"invalido ('{token_name.lexema}')"
            )

        # tabela de simbolos do escopo; se a funcao ja existe, o corpo e analisado
        # numa tabela descartavel para nao corromper a tabela/ASA original
        table = SymbolTable(name=function_name, ret_type=DataTypes.DATA_VOID)
        duplicada = function_name in self.global_table
        if duplicada:
            self.semantic_errors.append(
                f"Erro semantico na linha {token_name.n_linha}: funcao "
                f"'{function_name}' redeclarada"
            )
        else:
            self.global_table[function_name] = table
        self.current_table = table

        node_function = FunctionNode(function_name)
        node_function.line = token_name.n_linha

        self.consume("LBRACKET")
        self.parse_params_list()
        self.consume("RBRACKET")

        # TipoRetornoFuncao -> -> Type | epsilon
        if self.current_token().tipo == "ARROW":
            self.consume("ARROW")
            self.current_table.ret_type = self.parse_type()

        node_block = self.parse_block()
        node_function.children.append(node_block)

        if not duplicada:
            self.global_asa[function_name] = node_function

    # ListaParams -> ID : Type ListaParams2 | epsilon
    def parse_params_list(self):
        if self.current_token().tipo != "ID":
            return

        pos_param = 0
        while True:
            token_id = self.consume("ID")
            self.consume("COLON")
            param_type = self.parse_type()

            self.declare(
                SymbolRecord(name=token_id.lexema, datatype=param_type,
                             is_param=True, pos_param=pos_param),
                token_id.n_linha,
            )
            pos_param += 1

            if self.current_token().tipo == "COMMA":
                self.consume("COMMA")
            else:
                break

    # Bloco -> { Sequencia }
    def parse_block(self) -> Block:
        node_block = Block()
        node_block.line = self.current_token().n_linha
        self.consume("LBRACE")

        # Sequencia -> Declaracao Sequencia | Comando Sequencia | epsilon
        while self.current_token().tipo not in ["RBRACE", "EOF"]:
            if self.current_token().tipo == "LET":
                self.parse_declaration()
            else:
                node_comand = self.parse_comand()
                if node_comand:
                    node_block.children.append(node_comand)

        self.consume("RBRACE")
        return node_block

    # Declaracao -> let VarList : Type ;      (sem inicializacao)
    # VarList -> ID VarList2 ;  VarList2 -> , ID VarList2 | epsilon   (laco abaixo)
    def parse_declaration(self):
        self.consume("LET")

        ids = []  # (token, indice do token)
        idx = self.pos
        ids.append((self.consume("ID"), idx))
        while self.current_token().tipo == "COMMA":
            self.consume("COMMA")
            idx = self.pos
            ids.append((self.consume("ID"), idx))

        self.consume("COLON")
        intern_type = self.parse_type()

        if self.current_token().tipo == "SEMICOLON":
            self.consume("SEMICOLON")
        else:
            atual = self.current_token()
            self.syntactic_errors.append(
                f"Erro sintatico na linha {atual.n_linha}: esperado SEMICOLON, "
                f"encontrado '{atual.lexema}'"
            )
            # recuperacao: descarta ate o fim da declaracao
            while self.current_token().tipo not in ["SEMICOLON", "RBRACE", "EOF"]:
                self.pos += 1
            if self.current_token().tipo == "SEMICOLON":
                self.pos += 1

        for tk, idx in ids:
            self.declare(
                SymbolRecord(name=tk.lexema, datatype=intern_type,
                             is_param=False, pos_param=-1, decl_pos=idx),
                tk.n_linha,
            )

    def parse_comand(self) -> AstNode:
        """Wrapper: registra a linha do comando no no da ASA."""
        line = self.current_token().n_linha
        node = self._parse_comand()
        if node is not None and getattr(node, "line", None) is None:
            node.line = line
        return node

    # Comando -> ID AtribuicaoOuChamada | ComandoSe | while Expr Bloco
    #          | println ( FMT_STRING , ListaArgs ) ; | return Expr ;
    def _parse_comand(self) -> AstNode:
        token = self.current_token()

        if token.tipo == "ID":
            id_node = self.consume_id_node()

            # AtribuicaoOuChamada -> = Expr ;
            if self.current_token().tipo == "ASSIGN":
                self.consume("ASSIGN")
                expr_node = self.parse_expr()
                self.consume("SEMICOLON")
                return AssignNode(id_node=id_node, expr_node=expr_node)

            # AtribuicaoOuChamada -> ( ListaArgs ) ;
            elif self.current_token().tipo == "LBRACKET":
                self.consume("LBRACKET")
                args = self.parse_args()
                self.consume("RBRACKET")
                self.consume("SEMICOLON")
                return self.build_call(id_node.op, args)

            else:
                atual = self.current_token()
                self.syntactic_errors.append(
                    f"Erro sintatico na linha {atual.n_linha}: apos '{id_node.op}' "
                    f"esperado '=' ou '(', encontrado '{atual.lexema}'"
                )
                while self.current_token().tipo not in ["SEMICOLON", "RBRACE", "EOF"]:
                    self.pos += 1
                if self.current_token().tipo == "SEMICOLON":
                    self.pos += 1
                return None

        # ComandoSe -> if Expr Bloco ComandoSenao | Bloco
        elif token.tipo == "IF":
            return self.parse_if()

        elif token.tipo == "LBRACE":
            return self.parse_block()

        elif token.tipo == "WHILE":
            self.consume("WHILE")
            expr_node = self.parse_expr()
            block_node = self.parse_block()
            return WhileNode(expr_node, block_node)

        elif token.tipo == "PRINTLN":
            self.consume("PRINTLN")
            self.consume("LBRACKET")
            token_fmt = self.consume("FMT_STRING")
            print_node = PrintNode(fmt_string=token_fmt.lexema)

            self.consume("COMMA")
            print_node.children.extend(self.parse_args())

            self.consume("RBRACKET")
            self.consume("SEMICOLON")

            # println aparece na tabela do escopo, como no exemplo da especificacao
            self.current_table.insert_symbol(
                SymbolRecord("println", DataTypes.DATA_VOID, False, -1, is_function=True))
            return print_node

        elif token.tipo == "RETURN":
            self.consume("RETURN")
            expr_node = self.parse_expr()
            self.consume("SEMICOLON")
            return ReturnNode(expr_node)

        else:
            self.syntactic_errors.append(
                f"Erro sintatico na linha {token.n_linha}: comando invalido "
                f"'{token.lexema}'"
            )
            self.pos += 1
            return None

    def parse_if(self) -> AstNode:
        line = self.current_token().n_linha
        self.consume("IF")
        expr_node = self.parse_expr()
        true_block = self.parse_block()
        false_block = None

        # ComandoSenao -> else ComandoSe | epsilon
        if self.current_token().tipo == "ELSE":
            self.consume("ELSE")
            if self.current_token().tipo == "IF":
                false_block = self.parse_if()
            elif self.current_token().tipo == "LBRACE":
                false_block = self.parse_block()
            else:
                self.syntactic_errors.append(
                    f"Erro sintatico na linha {self.current_token().n_linha}: "
                    f"esperado 'if' ou '{{' apos 'else'"
                )
        node = IfNode(condition=expr_node, true_block=true_block,
                      false_block=false_block)
        node.line = line
        return node

    # ------------------------------------------------------ chamadas de funcao
    # ListaArgs -> Arg ListaArgs2 | epsilon
    def parse_args(self) -> list:
        args = []
        if self.current_token().tipo in INICIO_ARG:
            args.append(self.parse_arg())
            while self.current_token().tipo == "COMMA":
                self.consume("COMMA")
                args.append(self.parse_arg())
        return args

    # Arg -> ID ChamadaFuncao | INT_CONST | FLOAT_CONST | CHAR_LITERAL
    def parse_arg(self) -> AstNode:
        token = self.current_token()
        if token.tipo == "ID":
            return self.parse_id_or_call()
        constante = self.parse_constant()
        if constante is not None:
            return constante

        self.syntactic_errors.append(
            f"Erro sintatico na linha {token.n_linha}: argumento invalido "
            f"'{token.lexema}'"
        )
        if token.tipo not in SINCRONIZACAO:
            self.pos += 1
        return IdNode("erro")

    # ChamadaFuncao -> ( ListaArgs ) | epsilon
    def parse_id_or_call(self) -> AstNode:
        id_node = self.consume_id_node()
        if self.current_token().tipo == "LBRACKET":
            self.consume("LBRACKET")
            args = self.parse_args()
            self.consume("RBRACKET")
            call = self.build_call(id_node.op, args)
            call.line = id_node.line
            return call
        return id_node

    def parse_constant(self):
        token = self.current_token()
        if token.tipo == "INT_CONST":
            node = IntconstNode(value=self.consume("INT_CONST").lexema)
        elif token.tipo == "FLOAT_CONST":
            node = FloatconstNode(value=self.consume("FLOAT_CONST").lexema)
        elif token.tipo == "CHAR_LITERAL":
            node = CharconstNode(value=self.consume("CHAR_LITERAL").lexema)
        else:
            return None
        node.line = token.n_linha
        return node

    def build_call(self, name: str, args: list) -> CallNode:
        lexemas_args = [a.op for a in args if a.op is not None]
        self.current_table.insert_call(name, FunctionRegister(name=name, args=lexemas_args))

        call_node = CallNode(name)
        call_node.children.extend(args)
        return call_node

    # ------------------------------------------------------------- expressoes
    # precedencia (menor -> maior): ==, != | <, <=, >, >= | +, - | *, / | fator
    # Cada par 'X -> Y XOpc' / 'XOpc -> Op Y XOpc | epsilon' da gramatica vira um
    # laco (recursao a direita -> iteracao), montando a ASA associativa a esquerda.
    # Expr -> Rel ExprOpc ;  ExprOpc -> OpIgual Rel ExprOpc | epsilon ;  OpIgual -> == | !=
    def parse_expr(self) -> AstNode:
        node = self.parse_rel()
        while self.current_token().tipo in ["EQ", "NE"]:
            op_token = self.consume(self.current_token().tipo)
            right_node = self.parse_rel()
            node = RelOp(op=op_token.lexema, left=node, right=right_node)
            node.line = op_token.n_linha
        return node

    # Rel -> Adicao RelOpc ;  RelOpc -> OpRel Adicao RelOpc | epsilon ;  OpRel -> < | <= | > | >=
    def parse_rel(self) -> AstNode:
        node = self.parse_add()
        while self.current_token().tipo in ["LT", "LE", "GT", "GE"]:
            op_token = self.consume(self.current_token().tipo)
            right_node = self.parse_add()
            node = RelOp(op=op_token.lexema, left=node, right=right_node)
            node.line = op_token.n_linha
        return node

    # Adicao -> Termo AdicaoOpc ;  AdicaoOpc -> OpAdicao Termo AdicaoOpc | epsilon ;  OpAdicao -> + | -
    def parse_add(self) -> AstNode:
        node = self.parse_term()
        while self.current_token().tipo in ["PLUS", "MINUS"]:
            op_token = self.consume(self.current_token().tipo)
            right_node = self.parse_term()
            node = AritOp(op=op_token.lexema, left=node, right=right_node)
            node.line = op_token.n_linha
        return node

    # Termo -> Fator TermoOpc ;  TermoOpc -> OpMult Fator TermoOpc | epsilon ;  OpMult -> * | /
    def parse_term(self) -> AstNode:
        node = self.parse_factor()
        while self.current_token().tipo in ["MULT", "DIV"]:
            op_token = self.consume(self.current_token().tipo)
            right_node = self.parse_factor()
            node = AritOp(op=op_token.lexema, left=node, right=right_node)
            node.line = op_token.n_linha
        return node

    # Fator -> ID ChamadaFuncao | INT_CONST | FLOAT_CONST | CHAR_LITERAL | ( Expr )
    def parse_factor(self) -> AstNode:
        token = self.current_token()

        if token.tipo == "ID":
            return self.parse_id_or_call()

        constante = self.parse_constant()
        if constante is not None:
            return constante

        if token.tipo == "LBRACKET":
            self.consume("LBRACKET")
            node = self.parse_expr()
            self.consume("RBRACKET")
            return node

        self.syntactic_errors.append(
            f"Erro sintatico na linha {token.n_linha}: fator invalido "
            f"'{token.lexema}'"
        )
        # nao engole ';', ')', '}', ',' para o chamador conseguir se recuperar
        if token.tipo not in SINCRONIZACAO:
            self.pos += 1
        return IdNode("erro")
