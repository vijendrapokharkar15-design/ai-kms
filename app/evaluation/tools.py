"""Deterministic arithmetic tools the agent can call, so the model never does maths in its head.

They are deliberately GENERIC: no handbook thresholds or rules live here. The model still decides
which rule applies; the tools only make the numbers exact.
"""

import ast
import json
import operator
import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

# v1: first version. v2: scoped to numbers only, helpful refusal for dates and times
# (the model tried "Friday + 1 working day" with v1 and got lost in failed calls).
TOOLS_VERSION = "v2"

TWO_PLACES = Decimal("0.01")
NOT_NUMBERS = ("Only numbers are supported. Days, dates and times are not supported by this tool: "
               "count days and work out dates yourself.")
MAX_EXPRESSION_LENGTH = 200


class ToolError(ValueError):
    pass


def _number(value) -> Decimal:
    if isinstance(value, bool):
        raise ToolError("expected a number")
    text = str(value).replace(",", "").replace("£", "").strip()
    try:
        return Decimal(text)
    except InvalidOperation as exc:
        raise ToolError(f"not a number: {value!r}") from exc


def _fmt(d: Decimal) -> str:
    """Plain number text: 2500, 2500.5, 0.15 (no exponent, no trailing zeros)."""
    return format(d.normalize(), "f")


def vat_convert(amount, direction: str, rate_percent=20) -> dict:
    """direction: 'to_excluding' (amount includes VAT) or 'to_including' (amount excludes VAT)."""
    value, rate = _number(amount), _number(rate_percent)
    if value < 0 or rate < 0:
        raise ToolError("amount and rate must not be negative")
    factor = 1 + rate / 100
    if direction == "to_excluding":
        result = (value / factor).quantize(TWO_PLACES, ROUND_HALF_UP)
        statement = f"{_fmt(value)} including VAT is {_fmt(result)} excluding VAT (VAT {_fmt(rate)}%)"
    elif direction == "to_including":
        result = (value * factor).quantize(TWO_PLACES, ROUND_HALF_UP)
        statement = f"{_fmt(value)} excluding VAT is {_fmt(result)} including VAT (VAT {_fmt(rate)}%)"
    else:
        raise ToolError("direction must be 'to_excluding' or 'to_including'")
    return {"result": float(result), "statement": statement}


def compare(a, b) -> dict:
    x, y = _number(a), _number(b)
    relation = "less than" if x < y else "greater than" if x > y else "equal to"
    return {"relation": relation, "statement": f"{_fmt(x)} is {relation} {_fmt(y)}"}


_OPERATORS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.Mod: operator.mod,
}
_UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg}


def _eval(node) -> Decimal:
    if isinstance(node, ast.Expression):
        return _eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return Decimal(str(node.value))
    if isinstance(node, ast.BinOp) and type(node.op) in _OPERATORS:
        left, right = _eval(node.left), _eval(node.right)
        if isinstance(node.op, (ast.Div, ast.Mod)) and right == 0:
            raise ToolError("division by zero")
        return _OPERATORS[type(node.op)](left, right)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY:
        return _UNARY[type(node.op)](_eval(node.operand))
    raise ToolError("only numbers, + - * / %, and brackets are allowed")


def calculate(expression: str) -> dict:
    """Safe arithmetic. '15%' means 15/100, so '15% * 1200' works. Never uses eval()."""
    if not isinstance(expression, str) or not expression.strip():
        raise ToolError("expression must be a non-empty string")
    if len(expression) > MAX_EXPRESSION_LENGTH:
        raise ToolError("expression too long")
    if re.search(r"[A-Za-z]|\d:\d", expression):  # words (day names, 'working days') or clock times
        raise ToolError(NOT_NUMBERS)
    text = expression.replace(",", "").replace("£", "").replace("×", "*").replace("÷", "/")
    # "15%" -> "(15/100)"; a bare % between numbers stays the modulo operator
    text = re.sub(r"(\d+(?:\.\d+)?)\s*%(?!\s*\d)", r"(\1/100)", text)
    try:
        tree = ast.parse(text, mode="eval")
    except SyntaxError as exc:
        raise ToolError(f"could not parse: {expression!r}") from exc
    result = _eval(tree).quantize(Decimal("0.0001"), ROUND_HALF_UP)
    return {"result": float(result), "statement": f"{expression} = {_fmt(result)}"}


TOOLS = {"vat_convert": vat_convert, "compare": compare, "calculate": calculate}

# OpenAI function-calling definitions
TOOL_SPECS = [
    {"type": "function", "function": {
        "name": "vat_convert",
        "description": "Convert an amount between VAT-inclusive and VAT-exclusive. Use before comparing a "
                       "VAT-inclusive amount with a limit stated excluding VAT, or vice versa.",
        "parameters": {"type": "object", "properties": {
            "amount": {"type": "number", "description": "The amount to convert"},
            "direction": {"type": "string", "enum": ["to_excluding", "to_including"],
                          "description": "to_excluding if the amount includes VAT; to_including if it excludes VAT"},
            "rate_percent": {"type": "number", "description": "VAT rate in percent (default 20)"},
        }, "required": ["amount", "direction"]}}},
    {"type": "function", "function": {
        "name": "compare",
        "description": "Compare two numbers exactly. Use whenever you check a money amount or percentage "
                       "against a limit or threshold.",
        "parameters": {"type": "object", "properties": {
            "a": {"type": "number"}, "b": {"type": "number"},
        }, "required": ["a", "b"]}}},
    {"type": "function", "function": {
        "name": "calculate",
        "description": "Evaluate an arithmetic expression on numbers exactly, e.g. '15% * 1200' or "
                       "'(120000 - 8000) - 4000'. Numbers only: not for days, dates or times.",
        "parameters": {"type": "object", "properties": {
            "expression": {"type": "string", "description": "Numbers, + - * / %, and brackets only"},
        }, "required": ["expression"]}}},
]


def run_tool(name: str, arguments: str | dict) -> dict:
    """Runs a tool call from the model. Errors are returned to the model, never raised."""
    try:
        args = json.loads(arguments) if isinstance(arguments, str) else dict(arguments or {})
        if name not in TOOLS:
            raise ToolError(f"unknown tool {name}")
        return TOOLS[name](**args)
    except (ToolError, TypeError, json.JSONDecodeError) as exc:
        return {"error": str(exc)}
