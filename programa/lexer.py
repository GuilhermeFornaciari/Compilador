#Link do AFD base: https://canva.link/x84sbsstohedt39
from dataclasses import dataclass
import sys

@dataclass(frozen=True)
class Token:
    lexema: str
    tipo: str
    n_linha: int
    n_col: int


class Lexer:
    """
    Analisador léxico guiado por um AFD (tabela ESTADOS).

    Classes de entrada usadas na tabela (ver `classifica`):
        "espaco"  espaço, tab, \\r        "nl"     quebra de linha
        "letra"   [a-zA-Z]                 "digito" [0-9]
        "qualquer" (só nos estados de literal) qualquer caractere exceto "nl";
                   é consultado depois da transição explícita, então o
                   delimitador (' ou ") sempre tem prioridade.
        qualquer outro caractere é a própria classe (ex.: "+", "'", "_").

    Um token termina quando não há transição a partir do estado atual
    (maior casamento). Se o estado onde o AFD parou é final, o token é
    aceito; senão o lexema é registrado como erro léxico.
    """

    palavras_reservadas = {
        "fn": "FUNCTION",
        "main": "MAIN",
        "let": "LET",
        "int": "INT",
        "float": "FLOAT",
        "char": "CHAR",
        "if": "IF",
        "else": "ELSE",
        "while": "WHILE",
        "println": "PRINTLN",
        "return": "RETURN",
    }
    ESTADOS = {
        ("inicio","espaco"): "inicio",
        ("inicio","nl"): "inicio",
        ("inicio","("): "LBRACKET",
        ("inicio",")"): "RBRACKET",
        ("inicio","{"): "LBRACE",
        ("inicio","}"): "RBRACE",
        ("inicio",":"): "COLON",
        ("inicio",";"): "SEMICOLON",
        ("inicio",","): "COMMA",
        ("inicio","+"): "PLUS",
        ("inicio","*"): "MULT",
        ("inicio","/"): "DIV",
        ("inicio","="): "ASSIGN",
        ("ASSIGN","="): "EQ",
        ("inicio","-"): "MINUS",
        ("MINUS",">"): "ARROW",
        ("inicio","!"): "exclamation",
        ("exclamation","="): "NE",
        ("inicio",">"): "GT",
        ("GT","="): "GE",
        ("inicio","<"): "LT",
        ("LT","="): "LE",

        ("inicio","digito"): "INT_CONST",
        ("INT_CONST","digito"): "INT_CONST",
        ("INT_CONST","."): "dot",
        ("dot","digito"): "FLOAT_CONST",
        ("FLOAT_CONST","digito"): "FLOAT_CONST",

        ("inicio","letra"): "ID",
        ("ID","letra"): "ID",
        ("ID","digito"): "ID",
        ("ID","_"): "ID",

        # literal de caractere: ' (qualquer exceto ') '
        ("inicio","'"): "asp1",
        ("asp1","'"): "char_vazio",            # ''  (erro)
        ("asp1","qualquer"): "char1",
        ("char1","'"): "CHAR_LITERAL",
        ("char1","qualquer"): "char_longo",    # 'ab...  (erro)
        ("char_longo","qualquer"): "char_longo",
        ("char_longo","'"): "char_longo_fim",  # 'ab'    (erro)

        # string de formatação: " (qualquer exceto ")+ "
        ("inicio",'"'): "asp2",
        ("asp2",'"'): "string_vazia",          # ""  (erro)
        ("asp2","qualquer"): "meio_string",
        ("meio_string","qualquer"): "meio_string",
        ("meio_string",'"'): "FMT_STRING",
    }
    ESTADOS_FINAIS = {
        "LBRACKET","RBRACKET",
        "LBRACE","RBRACE",
        "COLON","SEMICOLON",
        "PLUS","MINUS",
        "COMMA", "ARROW",
        "MULT", "DIV",
        "EQ","NE",
        "GT","GE",
        "LT","LE",
        "ASSIGN",
        "INT_CONST",
        "FLOAT_CONST",
        "ID",
        "CHAR_LITERAL",
        "FMT_STRING",
    }
    # estados em que o "qualquer" vale (dentro de um literal)
    ESTADOS_LITERAL = {"asp1","char1","char_longo","asp2","meio_string"}

    # mensagem de erro quando o AFD para num estado NÃO final
    MENSAGENS_ERRO = {
        "asp1": "literal de caractere não fechado",
        "char1": "literal de caractere não fechado",
        "char_vazio": "literal de caractere vazio",
        "char_longo": "literal de caractere não fechado ou com mais de um caractere",
        "char_longo_fim": "literal de caractere com mais de um caractere",
        "asp2": "string de formatação não fechada",
        "meio_string": "string de formatação não fechada",
        "string_vazia": "string de formatação vazia",
        "dot": "número float incompleto (esperado dígito após '.')",
        "exclamation": "'!' isolado (esperado '!=')",
    }

    def __init__(self, source_code: str):
        self.source_code = source_code
        self.tamanho = len(source_code)
        self.pos = 0
        self.linha = 1
        self.coluna = 1
        self.tokens: list[Token] = []
        self.erros: list[str] = []

    def e_final(self) -> bool:
        return self.pos >= self.tamanho

    @classmethod
    def from_file(cls, filepath: str) -> "Lexer":
        with open(filepath, "r", encoding="utf-8") as f:
            return cls(f.read())

    @staticmethod
    def classifica(char: str) -> str:
        if char == "\n"                     : return "nl"
        if char in " \t\r"                  : return "espaco"
        if char.isascii() and char.isalpha(): return "letra"
        if char in "0123456789"             : return "digito"
        return char

    def _transicao(self, estado: str, classe: str):
        """delta(estado, classe); None se o AFD não tem transição."""
        prox = self.ESTADOS.get((estado, classe))
        if prox is None and estado in self.ESTADOS_LITERAL and classe != "nl":
            prox = self.ESTADOS.get((estado, "qualquer"))
        return prox

    def _avanca(self, c: str):
        self.pos += 1
        if c == "\n":
            self.linha += 1
            self.coluna = 1
        else:
            self.coluna += 1

    def _fecha_token(self, estado: str, lexema: str, linha: int, col: int):
        """O AFD parou em `estado`: aceita o token (estado final) ou registra erro."""
        if estado in self.ESTADOS_FINAIS:
            tipo = self.palavras_reservadas.get(lexema, "ID") if estado == "ID" else estado
            self.tokens.append(Token(lexema, tipo, linha, col))
        else:
            msg = self.MENSAGENS_ERRO.get(estado, "lexema inválido")
            self.erros.append(f"Erro léxico na linha {linha}, coluna {col}: {msg} {lexema!r}")

    def tokenize(self) -> tuple[list[Token], list[str]]:
        estado = "inicio"
        lexema = ""
        ini_linha, ini_col = self.linha, self.coluna  # posição do 1º caractere do lexema

        while not self.e_final():
            c = self.source_code[self.pos]
            prox = self._transicao(estado, self.classifica(c))

            if prox is not None:
                if estado == "inicio" and prox != "inicio":
                    ini_linha, ini_col = self.linha, self.coluna
                if prox != "inicio":
                    lexema += c
                estado = prox
                self._avanca(c)
            elif estado == "inicio":
                self.erros.append(
                    f"Erro léxico na linha {self.linha}, coluna {self.coluna}: "
                    f"símbolo inesperado {c!r}")
                self._avanca(c)
            else:
                # sem transição: fim do lexema (o caractere atual NÃO é consumido)
                self._fecha_token(estado, lexema, ini_linha, ini_col)
                estado = "inicio"
                lexema = ""

        if estado != "inicio":
            self._fecha_token(estado, lexema, ini_linha, ini_col)

        self.tokens.append(Token(lexema="", tipo="EOF", n_linha=self.linha, n_col=self.coluna))
        return self.tokens, self.erros

def main():
    if len(sys.argv) < 2:
        print("Uso: python lexer.py <caminho_arquivo>")
        return 1

    lexer = Lexer.from_file(sys.argv[1])
    tokens, erros = lexer.tokenize()

    for t in tokens:
        print(t)

    for erro in erros:
        print(erro, file=sys.stderr)

    return 0 if not erros else 1

if __name__ == "__main__":
    sys.exit(main())
