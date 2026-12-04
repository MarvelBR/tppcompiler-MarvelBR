"""
estado.py - Estado compartilhado entre as regras da gramática durante uma análise.

As regras ficam em módulos separados (grammar/), por isso leem e escrevem estes
valores por meio do módulo (estado.check_key, estado.root), e não por import
direto dos nomes, que copiaria o valor do momento do import.
"""

from src.myerror import MyError
from src.tpplexer.ply_lexer.methods import define_column

error_handler = MyError('ParserErrors')

# Código-fonte em análise (usado para calcular a coluna dos erros).
source_file = ""

# Imprimir as chaves dos erros em vez das mensagens.
check_key = False

# Gerar a árvore sintática.
check_gentree = False

# Raiz da árvore sintática, definida pela regra programa.
root = None

# Quantidade de erros sintáticos encontrados pelo parser.
erros_sintaticos = 0

# True quando uma regra p_*_error já reportou o erro.
handled_error = False

# p_error marca pendência; se nenhuma p_*_error cancelar, flush_generic_error imprime.
pending_generic_error = False


def _posicao_do_erro(p):
    """Índice (em p) do símbolo que serve de posição: o 'error', ou o 1º com linha."""
    indices = range(1, len(p.slice))
    for i in indices:
        if p.slice[i].type == 'error' and p.lineno(i):
            return i
    for i in indices:
        if p.lineno(i):
            return i
    return None


def report_error(key, p=None):
    """Imprime o erro sintático (com linha/coluna fora do modo -k) e cancela o ERR-SYN genérico pendente.

    p é a produção (YaccProduction) da regra p_*_error; é usada só para descobrir a posição.
    """
    global handled_error, pending_generic_error
    handled_error = True
    pending_generic_error = False

    linha = coluna = None
    i = _posicao_do_erro(p) if p is not None else None
    if i is not None:
        linha = p.lineno(i)
        coluna = define_column(source_file, p.lexpos(i))

    print(error_handler.newError(check_key, key, linha, coluna))
    from src.tppparser.mytree import MyNode
    return MyNode(name=f'{key}::{linha}' if linha else key, type='ERROR')


def flush_generic_error():
    """Emite ERR-SYN-EOF-INESPERADO se p_error viu token e nenhuma regra específica tratou."""
    global pending_generic_error
    if pending_generic_error and not handled_error:
        print(error_handler.newError(check_key, 'ERR-SYN-EOF-INESPERADO'))
    pending_generic_error = False


def reset_parse_state(source, ck, cg):
    """Reinicia o estado compartilhado no início de cada análise."""
    global root, source_file, check_key, check_gentree
    global handled_error, pending_generic_error, erros_sintaticos
    root = None
    source_file = source
    check_key = ck
    check_gentree = cg
    handled_error = False
    pending_generic_error = False
    erros_sintaticos = 0
