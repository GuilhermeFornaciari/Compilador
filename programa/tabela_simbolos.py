from enum import Enum


class DataTypes(Enum):
    DATA_ERROR = -1
    DATA_INT = 0
    DATA_FLOAT = 1
    DATA_CHAR = 2
    DATA_VOID = 3


class FunctionRegister:
    def __init__(self, name: str, args: list[str]):
        self.name = name            # lexema com o nome da func chamada
        self.args = args            # lexema dos argumentos
        self.num_args = len(args)   # numero de argumentos


class SymbolRecord:
    def __init__(self, name: str, datatype: DataTypes, is_param: bool,
                 pos_param: int, is_function: bool = False, decl_pos: int = -1):
        self.name = name            # nome da variavel ou func
        self.datatype = datatype    # tipo da variavel (ou tipo de retorno, se funcao)
        self.is_param = is_param    # flag se e variavel ou parametro
        self.pos_param = pos_param  # -1 para locais; 0, 1, ... para parametros
        self.call_refs = []         # referencias para FunctionRegister
        self.is_function = is_function  # True p/ funcoes chamadas (e println)
        self.decl_pos = decl_pos    # indice do token da declaracao (-1 = parametro)


class SymbolTable:
    def __init__(self, name: str, ret_type: DataTypes):
        self.name = name            # nome da funcao dona desse escopo
        self.ret_type = ret_type    # atributo separado para o tipo de retorno
        self.symbols = {}           # lexema -> SymbolRecord

    def insert_symbol(self, record: SymbolRecord) -> bool:
        """Retorna False (sem sobrescrever) se o nome ja existe no escopo."""
        if record.name in self.symbols:
            return False
        self.symbols[record.name] = record
        return True

    def insert_call(self, name_symbol: str, call: FunctionRegister):
        # a funcao chamada entra na tabela do escopo atual como simbolo de funcao;
        # o datatype (tipo de retorno) e resolvido no fim do parse
        if name_symbol not in self.symbols:
            self.symbols[name_symbol] = SymbolRecord(
                name_symbol, DataTypes.DATA_VOID, False, -1, is_function=True)
        self.symbols[name_symbol].call_refs.append(call)
