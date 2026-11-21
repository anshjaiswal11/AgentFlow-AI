"""
Calculator tool — safely evaluates mathematical expressions using the AST
module.  eval() is never called; only a strict whitelist of AST node types
and function names is permitted.
"""

from __future__ import annotations

import ast
import logging
import math
import operator
from typing import Any, Dict, Optional

from pydantic import BaseModel, Field, field_validator

from app.tools.base import BaseTool, ToolResult

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Whitelist configuration
# ---------------------------------------------------------------------------

# Binary operators allowed in expressions
_SAFE_BINOPS: Dict[type, Any] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

# Unary operators allowed
_SAFE_UNARYOPS: Dict[type, Any] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

# Named functions allowed in expressions (name -> callable)
_SAFE_FUNCTIONS: Dict[str, Any] = {
    "sqrt": math.sqrt,
    "abs": abs,
    "round": round,
    "floor": math.floor,
    "ceil": math.ceil,
    "min": min,
    "max": max,
    "log": math.log,
    "log2": math.log2,
    "log10": math.log10,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "asin": math.asin,
    "acos": math.acos,
    "atan": math.atan,
    "atan2": math.atan2,
    "exp": math.exp,
    "pow": math.pow,
    "degrees": math.degrees,
    "radians": math.radians,
    "factorial": math.factorial,
    "gcd": math.gcd,
    "hypot": math.hypot,
    "pi": None,   # constant, handled specially
    "e": None,    # constant, handled specially
    "tau": None,  # constant, handled specially
    "inf": None,  # constant, handled specially
}

# Named constants
_SAFE_CONSTANTS: Dict[str, float] = {
    "pi": math.pi,
    "e": math.e,
    "tau": math.tau,
    "inf": math.inf,
}

# ---------------------------------------------------------------------------
# Input schema
# ---------------------------------------------------------------------------

class CalculatorInput(BaseModel):
    expression: str = Field(
        ...,
        description="Mathematical expression to evaluate, e.g. '2 + 2 * sqrt(16)'",
        min_length=1,
        max_length=500,
    )

    @field_validator("expression")
    @classmethod
    def no_dangerous_chars(cls, v: str) -> str:
        # Quick sanity-check before AST parsing
        forbidden = ["__", "import", "exec", "eval", "open", "compile"]
        lower = v.lower()
        for token in forbidden:
            if token in lower:
                raise ValueError(f"Forbidden token in expression: {token!r}")
        return v

# ---------------------------------------------------------------------------
# AST evaluator
# ---------------------------------------------------------------------------

class _SafeEvaluator(ast.NodeVisitor):
    """
    Walks the AST of a mathematical expression and evaluates it
    without calling Python's eval().
    """

    # Maximum recursion depth to prevent deeply-nested DoS attacks
    MAX_DEPTH = 50

    def __init__(self) -> None:
        self._depth = 0

    def _visit(self, node: ast.AST) -> Any:
        self._depth += 1
        if self._depth > self.MAX_DEPTH:
            raise ValueError("Expression is too deeply nested.")
        try:
            return self.visit(node)
        finally:
            self._depth -= 1

    # --- Literals ---

    def visit_Constant(self, node: ast.Constant) -> Any:
        if isinstance(node.value, (int, float, complex)):
            return node.value
        raise ValueError(f"Unsupported constant type: {type(node.value).__name__}")

    # Python < 3.8 compat
    def visit_Num(self, node: Any) -> Any:  # type: ignore[override]
        return node.n

    # --- Names (constants like pi, e) ---

    def visit_Name(self, node: ast.Name) -> Any:
        if node.id in _SAFE_CONSTANTS:
            return _SAFE_CONSTANTS[node.id]
        raise ValueError(f"Unknown name: {node.id!r}")

    # --- Binary operations ---

    def visit_BinOp(self, node: ast.BinOp) -> Any:
        op_type = type(node.op)
        if op_type not in _SAFE_BINOPS:
            raise ValueError(f"Unsupported operator: {op_type.__name__}")
        left = self._visit(node.left)
        right = self._visit(node.right)
        try:
            return _SAFE_BINOPS[op_type](left, right)
        except ZeroDivisionError:
            raise ValueError("Division by zero.")
        except (OverflowError, ValueError) as exc:
            raise ValueError(f"Math error: {exc}") from exc

    # --- Unary operations ---

    def visit_UnaryOp(self, node: ast.UnaryOp) -> Any:
        op_type = type(node.op)
        if op_type not in _SAFE_UNARYOPS:
            raise ValueError(f"Unsupported unary operator: {op_type.__name__}")
        operand = self._visit(node.operand)
        return _SAFE_UNARYOPS[op_type](operand)

    # --- Function calls ---

    def visit_Call(self, node: ast.Call) -> Any:
        # Only bare Name calls allowed (no attribute access like math.sqrt)
        if not isinstance(node.func, ast.Name):
            raise ValueError("Only simple function calls are allowed (no attribute access).")

        func_name = node.func.id
        if func_name not in _SAFE_FUNCTIONS or _SAFE_FUNCTIONS[func_name] is None:
            raise ValueError(f"Function {func_name!r} is not allowed.")

        func = _SAFE_FUNCTIONS[func_name]
        args = [self._visit(arg) for arg in node.args]

        if node.keywords:
            raise ValueError("Keyword arguments are not supported in expressions.")

        try:
            return func(*args)
        except (ValueError, TypeError, OverflowError) as exc:
            raise ValueError(f"Error calling {func_name}(): {exc}") from exc

    # --- Catch-all ---

    def generic_visit(self, node: ast.AST) -> Any:  # type: ignore[override]
        raise ValueError(f"Unsupported AST node type: {type(node).__name__}")


def _safe_eval(expression: str) -> float:
    """Parse and evaluate *expression* using the whitelist AST evaluator."""
    try:
        tree = ast.parse(expression, mode="eval")
    except SyntaxError as exc:
        raise ValueError(f"Syntax error in expression: {exc}") from exc

    evaluator = _SafeEvaluator()
    result = evaluator._visit(tree.body)
    if not isinstance(result, (int, float)):
        raise ValueError(f"Expression did not evaluate to a number (got {type(result).__name__}).")
    return float(result)


# ---------------------------------------------------------------------------
# Tool class
# ---------------------------------------------------------------------------

class CalculatorTool(BaseTool):
    name = "calculator"
    description = (
        "Safely evaluates mathematical expressions. "
        "Supports arithmetic (+, -, *, /, //, %, **), "
        "and functions: sqrt, abs, round, floor, ceil, min, max, "
        "log, log2, log10, sin, cos, tan, asin, acos, atan, atan2, "
        "exp, pow, degrees, radians, factorial, gcd, hypot. "
        "Constants: pi, e, tau, inf."
    )
    input_schema = CalculatorInput
    requires_approval = False

    async def execute(self, input_data: Dict[str, Any], user_id: str) -> ToolResult:
        try:
            validated = self.validate_input(input_data)
        except ValueError as exc:
            return ToolResult(success=False, output=None, error=str(exc))

        expression = validated.expression.strip()

        try:
            result = _safe_eval(expression)
        except ValueError as exc:
            return ToolResult(success=False, output=None, error=str(exc))
        except Exception as exc:
            logger.exception("Unexpected error in CalculatorTool for expression %r", expression)
            return ToolResult(success=False, output=None, error=f"Unexpected error: {exc}")

        # Format nicely: avoid trailing .0 for whole numbers
        if result == int(result) and not math.isinf(result) and not math.isnan(result):
            formatted = str(int(result))
        else:
            formatted = f"{result:.10g}"

        output_text = f"{expression} = {formatted}"
        return ToolResult(
            success=True,
            output=result,
            metadata={
                "expression": expression,
                "result_formatted": formatted,
                "output_text": output_text,
            },
        )
