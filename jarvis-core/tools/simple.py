from langchain_core.tools import tool
from datetime import datetime
import math


@tool
async def calculator(expression: str) -> str: # UNSAFE, ONLY FOR DEMO PURPOSES
    """
    Evaluate a mathematical expression.

    Args:
        expression: A mathematical expression like "2 + 2" or "sqrt(16)"

    Returns:
        The result of the calculation
    """
    allowed = {
        "abs": abs, "round": round, "min": min, "max": max,
        "sum": sum, "pow": pow,
        "sqrt": math.sqrt, "sin": math.sin, "cos": math.cos,
        "tan": math.tan, "log": math.log, "log10": math.log10,
        "pi": math.pi, "e": math.e
    }
    try:
        result = eval(expression, {"__builtins__": {}}, allowed)
        return str(result)
    except Exception as e:
        return f"Error: {e}"


@tool
async def get_current_time(timezone: str = "UTC") -> str:
    """
    Get the current date and time.

    Args:
        timezone: Timezone name (default UTC)

    Returns:
        Current date and time as string
    """
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC")


@tool
async def string_length(text: str) -> str:
    """
    Get the length of a string.

    Args:
        text: The string to measure

    Returns:
        The length of the string
    """
    return str(len(text))
