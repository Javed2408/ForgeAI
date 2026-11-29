from __future__ import annotations

import ast
import operator

from pydantic import BaseModel, Field

from forgeai.tools.registry import Tool

_OPS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
    ast.Mod: operator.mod, ast.Pow: operator.pow, ast.USub: operator.neg, ast.UAdd: operator.pos,
}


class CalculatorInput(BaseModel):
    expression: str = Field(min_length=1, max_length=200, description="arithmetic, e.g. '12 * 45.50 + 30'")


def _eval(node: ast.AST) -> float:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        left, right = _eval(node.left), _eval(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > 10:
            raise ValueError("exponent too large")
        return _OPS[type(node.op)](left, right)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval(node.operand))
    raise ValueError("only numbers and + - * / % ** ( ) are allowed")


def calculate(args: CalculatorInput) -> dict:
    expr = args.expression.replace(",", "")
    try:
        tree = ast.parse(expr, mode="eval")
    except SyntaxError as e:
        raise ValueError(f"not a valid expression: {args.expression}") from e
    value = _eval(tree.body)
    return {"expression": args.expression, "value": round(value, 6)}


TOOL = Tool(
    name="calculator",
    description="Safe arithmetic for totals, costs, quantities and differences.",
    input_model=CalculatorInput,
    fn=calculate,
    signals=("calculate", "calculation", "compute", "total", "cost", "costs", "sum", "multiply", "reorder quantit", "order quantit"),
)
