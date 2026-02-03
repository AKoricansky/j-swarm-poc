from .simple import calculator, get_current_time, string_length
from .api import web_search, get_weather

TOOL_REGISTRY = {
    "calculator": calculator,
    "get_current_time": get_current_time,
    "string_length": string_length,
    "web_search": web_search,
    "get_weather": get_weather,
}
