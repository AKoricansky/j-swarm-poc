from langchain_core.tools import tool
import aiohttp
import os


@tool
async def web_search(query: str) -> str:
    """
    Search the web for information.

    Args:
        query: The search query

    Returns:
        Search results
    """
    api_key = os.environ.get("TAVILY_API_KEY")
    if not api_key:
        return "Error: TAVILY_API_KEY not configured"

    async with aiohttp.ClientSession() as session:
        async with session.post(
            "https://api.tavily.com/search",
            json={"query": query, "api_key": api_key, "max_results": 3}
        ) as resp:
            if resp.status != 200:
                return f"Error: Search failed with status {resp.status}"
            data = await resp.json()
            results = data.get("results", [])
            return "\n\n".join(
                f"**{r['title']}**\n{r['content']}" for r in results
            ) or "No results found"


@tool
async def get_weather(city: str) -> str:
    """
    Get current weather for a city.

    Args:
        city: City name

    Returns:
        Current weather information
    """
    async with aiohttp.ClientSession() as session:
        # First geocode the city
        async with session.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": city, "count": 1}
        ) as resp:
            if resp.status != 200:
                return f"Error: Could not find city {city}"
            geo = await resp.json()
            if not geo.get("results"):
                return f"Error: City {city} not found"
            loc = geo["results"][0]
            lat, lon = loc["latitude"], loc["longitude"]

        # Get weather
        async with session.get(
            "https://api.open-meteo.com/v1/forecast",
            params={"latitude": lat, "longitude": lon, "current_weather": "true"}
        ) as resp:
            if resp.status != 200:
                return f"Error: Weather fetch failed for {city}"
            data = await resp.json()
            w = data["current_weather"]
            return f"{loc['name']}, {loc.get('country', '')}: {w['temperature']}°C, wind {w['windspeed']} km/h"
