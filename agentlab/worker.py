"""Restricted evaluator for the bundled pure-function fixtures.

This is a narrow AST allowlist, not an operating-system security sandbox.
Run only trusted local experiments. The parent imposes a wall-clock timeout.
"""
import ast
import json
import sys
from pathlib import Path

BUILTINS = {name: value for name, value in {
    "len": len, "sum": sum, "min": min, "max": max, "range": range,
    "zip": zip, "enumerate": enumerate, "sorted": sorted, "abs": abs,
    "all": all, "any": any, "int": int, "bool": bool,
}.items()}
NODES = (
    ast.Module, ast.FunctionDef, ast.arguments, ast.arg, ast.Return,
    ast.Assign, ast.Name, ast.Load, ast.Store, ast.Constant, ast.BinOp,
    ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod,
    ast.UnaryOp, ast.USub, ast.UAdd, ast.Not, ast.BoolOp, ast.And, ast.Or,
    ast.Compare, ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE,
    ast.If, ast.IfExp, ast.Call, ast.List, ast.Tuple, ast.Subscript,
    ast.Slice, ast.ListComp, ast.GeneratorExp, ast.comprehension,
    ast.For, ast.Pass,
)


def validate(source):
    if len(source) > 20000:
        raise ValueError("Source too large")
    tree = ast.parse(source)
    if not tree.body or any(not isinstance(n, ast.FunctionDef) for n in tree.body):
        raise ValueError("Only top-level pure functions are allowed")
    functions = {n.name for n in tree.body}
    if len(functions) != len(tree.body) or functions.intersection(BUILTINS):
        raise ValueError("Duplicate or reserved function name")
    for node in ast.walk(tree):
        if not isinstance(node, NODES):
            raise ValueError(f"Unsupported syntax: {type(node).__name__}")
        if isinstance(node, ast.FunctionDef):
            if node.decorator_list or node.returns or node.type_comment or node.name.startswith("_"):
                raise ValueError("Decorators and annotations are unsupported")
            if node.args.defaults or node.args.kw_defaults or node.args.vararg or node.args.kwarg or node.args.kwonlyargs:
                raise ValueError("Only positional arguments are supported")
        if isinstance(node, ast.arg) and (node.annotation or node.arg.startswith("_")):
            raise ValueError("Invalid argument")
        if isinstance(node, ast.Name) and node.id.startswith("_"):
            raise ValueError("Private names are unsupported")
        if isinstance(node, ast.Call) and (
            not isinstance(node.func, ast.Name) or node.func.id not in set(BUILTINS) | functions or node.keywords
        ):
            raise ValueError("Unsupported function call")
        if isinstance(node, ast.Constant):
            if type(node.value) not in (int, float, bool, str, type(None)):
                raise ValueError("Unsupported constant")
            if isinstance(node.value, (int, float)) and abs(node.value) > 1000000:
                raise ValueError("Numeric constant too large")
    return tree


def main():
    data = json.load(sys.stdin)
    source = Path(sys.argv[1]).read_text(encoding="utf-8")
    tree = validate(source)
    env = {"__builtins__": BUILTINS}
    exec(compile(tree, "<fixture>", "exec"), env)
    results = []
    for name, cases in data.items():
        if name not in {n.name for n in tree.body}:
            results.append({"function": name, "pass": False, "error": "Missing function"})
            continue
        for args, expected in cases:
            try:
                actual = env[name](*args)
                ok = type(actual) is type(expected) and actual == expected
                results.append({"function": name, "args": args, "expected": expected,
                                "actual": actual, "pass": ok})
            except Exception as exc:
                results.append({"function": name, "pass": False, "error": str(exc)[:200]})
    print(json.dumps(results))


if __name__ == "__main__":
    main()
