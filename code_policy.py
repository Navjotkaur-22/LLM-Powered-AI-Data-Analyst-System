"""Restricted pandas expression grammar; OS isolation remains mandatory."""
import ast

METHODS = frozenset('sum mean median min max count size std var nunique unique value_counts groupby sort_values sort_index head tail reset_index rename dropna fillna isna isnull notna notnull round abs corr describe idxmax idxmin nlargest nsmallest duplicated drop_duplicates isin between astype copy'.split())
ATTRS = METHODS | {'shape', 'columns', 'index', 'loc', 'iloc', 'dt', 'year', 'month', 'day'}
BUILTINS = {'len': len, 'sum': sum, 'min': min, 'max': max, 'round': round, 'abs': abs}
NODES = (ast.Module, ast.Assign, ast.Expr, ast.Name, ast.Load, ast.Store,
         ast.Constant, ast.Subscript, ast.Slice, ast.Attribute, ast.Call,
         ast.keyword, ast.List, ast.Tuple, ast.Dict, ast.BinOp, ast.UnaryOp,
         ast.Compare, ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv,
         ast.Mod, ast.USub, ast.UAdd, ast.Invert, ast.BitAnd, ast.BitOr,
         ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE)

def validate_code(code):
    if not isinstance(code, str) or len(code) > 8000:
        return False, 'Code exceeds limit.'
    try:
        tree = ast.parse(code)
    except (SyntaxError, RecursionError):
        return False, 'Invalid Python syntax.'
    nodes = list(ast.walk(tree))
    if len(nodes) > 600:
        return False, 'Expression is too complex.'
    assigned = {'df'} | set(BUILTINS)
    has_result = False
    for statement in tree.body:
        if not isinstance(statement, ast.Assign) or len(statement.targets) != 1:
            return False, 'Only assignments are supported.'
        target = statement.targets[0]
        if not isinstance(target, ast.Name) or target.id.startswith('_') or target.id in assigned & ({'df'} | set(BUILTINS)):
            return False, 'Invalid assignment target.'
        for node in ast.walk(statement.value):
            if isinstance(node, ast.Name) and node.id not in assigned:
                return False, 'Unknown variable.'
        assigned.add(target.id)
        has_result |= target.id == 'result'
    for node in nodes:
        if not isinstance(node, NODES):
            return False, 'Unsupported Python operation.'
        if isinstance(node, ast.Attribute) and node.attr not in ATTRS:
            return False, 'Unsupported dataframe attribute.'
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                if node.func.id not in BUILTINS:
                    return False, 'Unsupported function.'
            elif not isinstance(node.func, ast.Attribute) or node.func.attr not in METHODS:
                return False, 'Unsupported method.'
            if any(k.arg is None or k.arg == 'inplace' for k in node.keywords):
                return False, 'Unsupported keyword.'
        if isinstance(node, ast.Constant) and not isinstance(node.value, (str, int, float, bool, type(None))):
            return False, 'Unsupported constant.'
    return (True, None) if has_result else (False, 'Assign an output to result.')
