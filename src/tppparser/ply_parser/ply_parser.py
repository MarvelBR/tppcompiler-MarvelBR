import sys
import ply.yacc as yacc
import logging

# Get the token map from the lexer.  This is required.
from src.tpplexer.ply_lexer.tokens import tokens
from src.tpplexer.ply_lexer.methods import define_column
from src.tppparser.base import BaseParser
from src.tppparser.ply_parser import estado
from src.tppparser.ply_parser.newline_filter import NewlineFilter

# Regras da gramática (funções p_*), separadas por categoria em grammar/.
from src.tppparser.ply_parser.grammar import *

from anytree.exporter import DotExporter, UniqueDotExporter
from anytree import RenderTree, AsciiStyle

logging.basicConfig(
     level = logging.DEBUG,
     filename = "parser.log",
     filemode = "w",
     format = "%(filename)10s:%(lineno)4d:%(message)s"
)
log = logging.getLogger()

# NEWLINE não é produzido pelos analisadores léxicos: é inserido pelo
# NewlineFilter, entre o lexer e o parser.
tokens = list(tokens) + ['NEWLINE']

# Regra genérica de tratamento de erros. Se não existir um p_regra_error para tratar o erro, vem para essa geral.
def p_error(p):
    estado.erros_sintaticos += 1
    if p:
        # Adia a impressão: se uma p_*_error tratar o erro, report_error cancela a pendência.
        estado.pending_generic_error = True
        if not estado.check_key:
            token = p
            line = token.lineno
            column = define_column(estado.source_file, token.lexpos)
            # Em modo verboso ainda mostra o token problemático imediatamente.
            print("Erro:[{line},{column}]: Erro próximo ao token '{token}'".format(
                line=line, column=column, token=token.value))
    else:
        if not estado.handled_error:
            print(estado.error_handler.newError(estado.check_key, "ERR-SYN-EOF-INESPERADO"))
        estado.pending_generic_error = False


class PLYParser(BaseParser):
    """
    Classe do analisador sintático baseado em PLY (Yacc).
    """

    # Construtor
    def __init__(self, check_key: bool = False, check_gentree: bool = False, lexer: str = "ply", debug: bool = False, **kwargs):
        self.check_key = check_key
        self.check_gentree = check_gentree
        self.lexer_strategy = lexer
        # module=: as regras (funções p_*) são procuradas neste módulo, que as
        # importa de grammar/.
        if debug:
            # Debug do LALR: tabelas e conflitos shift/reduce e reduce/reduce em parser.out;
            # o resumo dos conflitos vai para o stderr.
            dbg = logging.getLogger("tpp_parser_debug")
            dbg.setLevel(logging.DEBUG)
            dbg.propagate = False
            dbg.addHandler(logging.FileHandler("parser.out", mode="w", encoding="utf-8"))
            debuglog, errorlog = dbg, yacc.PlyLogger(sys.stderr)
        else:
            debuglog, errorlog = log, yacc.NullLogger()
        self.parser = yacc.yacc(module=sys.modules[__name__], method="LALR", optimize=not debug,
                                start='programa', debug=debug, debuglog=debuglog,
                                write_tables=False, tabmodule='tpp_parser_tab',
                                errorlog=errorlog)

    def parse(self, source_code: str, filename: str = "", check_key: bool = None, check_gentree: bool = None,
              relatorio: bool = True, **kwargs):
        """
        Analisa source_code e retorna a árvore sintática.

        relatorio: imprime o resumo da análise (WAR-SYN-ANA-SUCCESS, ERR-SYN-IRRECUPERAVEL...).
        Quando a análise sintática é uma etapa intermediária (--sema, --gencode), a CLI
        passa relatorio=False; os erros de sintaxe continuam sendo impressos.
        Depois da análise, self.erros tem a quantidade de erros de sintaxe.
        """
        ck = check_key if check_key is not None else self.check_key
        cg = check_gentree if check_gentree is not None else self.check_gentree
        estado.reset_parse_state(source_code, ck, cg)

        from src.tpplexer import get_lexer
        lexer = NewlineFilter(get_lexer(self.lexer_strategy, check_key=ck))
        try:
            ast = self.parser.parse(source_code, lexer=lexer)
        except AttributeError:
            # Filho None após recuperação incompleta: trata como falha de parse.
            ast = None

        estado.flush_generic_error()
        self.erros = estado.erros_sintaticos

        if estado.root and estado.root.children != () and cg:
            if relatorio:
                print(estado.error_handler.newError(ck, 'WAR-SYN-GEN-SYNTAX-TREE'))
            if filename:
                try:
                    UniqueDotExporter(estado.root).to_picture(filename + ".unique.ast.png")
                    DotExporter(estado.root).to_dotfile(filename + ".ast.dot")
                    UniqueDotExporter(estado.root).to_dotfile(filename + ".unique.ast.dot")
                    with open(filename + ".ascii_tree.txt", "w") as f:
                        f.write(RenderTree(estado.root, style=AsciiStyle()).by_attr())
                except Exception:
                    pass
                if relatorio:
                    print(estado.error_handler.newError(ck, 'WAR-SYN-OUTPUT-FILE', file=filename + ".unique.ast.png"))
            elif relatorio:
                print(estado.error_handler.newError(ck, 'WAR-SYN-OUTPUT-FILE'))
            if relatorio:
                print(estado.error_handler.newError(ck, 'WAR-SYN-ANA-SUCCESS'))
        elif relatorio:
            print(estado.error_handler.newError(ck, "ERR-SYN-IRRECUPERAVEL"))
            print(estado.error_handler.newError(ck, 'WAR-SYN-NOT-GEN-SYNTAX-TREE'))

        return estado.root or ast

