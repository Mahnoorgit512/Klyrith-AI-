"""Safe arithmetic calculator for Klyrith AI.

Only numeric arithmetic expressions are evaluated. This module never uses eval()
and never executes user-provided Python code.
"""

import ast
import math
import operator


MAX_EXPRESSION_LENGTH = 256
MAX_AST_NODES = 64
MAX_INTEGER_DIGITS = 256
MAX_INTEGER_POWER_BITS = 850
MAX_EXPONENT_MAGNITUDE = 100
MAX_FLOAT_MAGNITUDE = 1e100


_BINARY_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

_UNARY_OPERATORS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}


def _validate_number(value):
    """Reject booleans, complex values, non-finite floats and oversized results."""
    if type(value) not in (int, float):
        raise ValueError("Only real integer and decimal numbers are supported.")

    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("The calculation produced a non-finite result.")
        if abs(value) > MAX_FLOAT_MAGNITUDE:
            raise ValueError("The calculation result is too large.")
    else:
        if len(str(abs(value))) > MAX_INTEGER_DIGITS:
            raise ValueError("The calculation result is too large.")

    return value


def _evaluate_node(node):
    """Evaluate only explicitly permitted AST node types."""
    if isinstance(node, ast.Expression):
        return _evaluate_node(node.body)

    if isinstance(node, ast.Constant):
        return _validate_number(node.value)

    if isinstance(node, ast.UnaryOp):
        operation = _UNARY_OPERATORS.get(type(node.op))
        if operation is None:
            raise ValueError("This unary operator is not supported.")
        return _validate_number(operation(_evaluate_node(node.operand)))

    if isinstance(node, ast.BinOp):
        operation = _BINARY_OPERATORS.get(type(node.op))
        if operation is None:
            raise ValueError("This arithmetic operator is not supported.")

        left = _validate_number(_evaluate_node(node.left))
        right = _validate_number(_evaluate_node(node.right))

        if isinstance(node.op, ast.Pow):
            if abs(right) > MAX_EXPONENT_MAGNITUDE:
                raise ValueError(
                    f"Exponent magnitude cannot exceed {MAX_EXPONENT_MAGNITUDE}."
                )

            if (
                type(left) is int
                and type(right) is int
                and right > 0
                and abs(left) > 1
                and left.bit_length() * right > MAX_INTEGER_POWER_BITS
            ):
                raise ValueError("The exponentiation result would be too large.")

        result = operation(left, right)
        return _validate_number(result)

    # Reject names, function calls, attributes, imports,
    # and every other unsupported Python construct.
    raise ValueError("Only basic arithmetic expressions are allowed.")


def safe_calculate(expression):
    """Safely evaluate a bounded arithmetic expression and return a number."""
    if not isinstance(expression, str) or not expression.strip():
        raise ValueError("A non-empty arithmetic expression is required.")

    expression = expression.strip()

    if len(expression) > MAX_EXPRESSION_LENGTH:
        raise ValueError(
            f"Expression is too long (maximum {MAX_EXPRESSION_LENGTH} characters)."
        )

    try:
        parsed = ast.parse(expression, mode="eval")
    except (SyntaxError, ValueError, RecursionError) as error:
        raise ValueError("Invalid arithmetic expression.") from error

    if sum(1 for _ in ast.walk(parsed)) > MAX_AST_NODES:
        raise ValueError("Expression is too complex.")

    try:
        return _evaluate_node(parsed)
    except ZeroDivisionError as error:
        raise ValueError("Division by zero is not allowed.") from error
    except (OverflowError, RecursionError) as error:
        raise ValueError("The calculation exceeds the supported limits.") from error
    except (TypeError, ArithmeticError) as error:
        raise ValueError(
            "The arithmetic expression could not be calculated."
        ) from error