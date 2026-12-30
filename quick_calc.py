# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Quick Calc: eval kullanmayan AST tabanlı güvenli hesap makinesi (sıfır API)."""

import ast
import operator
from typing import Any

_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


def _eval_node(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _eval_node(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        left = _eval_node(node.left)
        right = _eval_node(node.right)
        if isinstance(node.op, (ast.Div, ast.FloorDiv, ast.Mod)) and right == 0:
            raise ZeroDivisionError("Sıfıra bölme hatası.")
        return float(_OPS[type(node.op)](left, right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
        return float(_OPS[type(node.op)](_eval_node(node.operand)))
    raise ValueError("Desteklenmeyen matematik ifadesi.")


def calc_expression(expr: str) -> str:
    clean = (expr or "").strip().replace(",", ".").replace("^", "**")
    if not clean:
        return "Hesaplanacak ifade boş."
    try:
        tree = ast.parse(clean, mode="eval")
        val = _eval_node(tree)
        if val.is_integer():
            return f"Sonuç: {int(val)}"
        return f"Sonuç: {round(val, 6)}"
    except Exception as exc:
        return f"Quick Calc hatası: {exc}"


if __name__ == "__main__":
    print(calc_expression("(115 + 77) / 2"))