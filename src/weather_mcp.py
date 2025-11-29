"""Weather MCP Server using Open-Meteo API

このMCPサーバーは、AIエージェントが天気情報を取得するためのツールを提供します。
Open-Meteo APIを使用して、現在の天気、天気予報、都市の位置情報を取得できます。

2つの方法でツールを公開:
1. FastMCP: MCPプロトコル経由でツールを公開（チーム共有用）
2. strands @tool: strands-agents直接統合用
"""
import httpx
from typing import Optional
from fastmcp import FastMCP
from strands.tools import tool

# MCPサーバーの初期化
mcp = FastMCP("Weather Service")


@mcp.tool()
async def get_current_weather(
    latitude: float,
    longitude: float,
    timezone: str = "Asia/Tokyo"
) -> dict:
    """
    指定された緯度・経度の現在の天気情報を取得します。

    Args:
        latitude: 緯度（例: 35.6762 for Tokyo）
        longitude: 経度（例: 139.6503 for Tokyo）
        timezone: タイムゾーン（デフォルト: Asia/Tokyo）

    Returns:
        現在の天気情報を含む辞書
    """
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "current": "temperature_2m,relative_humidity_2m,precipitation,weather_code,wind_speed_10m",
        "timezone": timezone
    }

    async with httpx.AsyncClient() as client:
        response = await client.get(url, params=params)
        response.raise_for_status()
        data = response.json()

        current = data.get("current", {})
        return {
            "latitude": latitude,
            "longitude": longitude,
            "timezone": timezone,
            "temperature": current.get("temperature_2m"),
            "humidity": current.get("relative_humidity_2m"),
            "precipitation": current.get("precipitation"),
            "weather_code": current.get("weather_code"),
            "wind_speed": current.get("wind_speed_10m"),
            "time": current.get("time")
        }


@mcp.tool()
async def get_weather_forecast(
    latitude: float,
    longitude: float,
    days: int = 7,
    timezone: str = "Asia/Tokyo"
) -> dict:
    """
    指定された緯度・経度の天気予報を取得します。

    Args:
        latitude: 緯度（例: 35.6762 for Tokyo）
        longitude: 経度（例: 139.6503 for Tokyo）
        days: 予報日数（1-16日、デフォルト: 7日）
        timezone: タイムゾーン（デフォルト: Asia/Tokyo）

    Returns:
        天気予報情報を含む辞書
    """
    if days < 1 or days > 16:
        raise ValueError("days must be between 1 and 16")

    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,wind_speed_10m_max",
        "timezone": timezone,
        "forecast_days": days
    }

    async with httpx.AsyncClient() as client:
        response = await client.get(url, params=params)
        response.raise_for_status()
        data = response.json()

        daily = data.get("daily", {})
        return {
            "latitude": latitude,
            "longitude": longitude,
            "timezone": timezone,
            "forecast_days": days,
            "dates": daily.get("time", []),
            "temperature_max": daily.get("temperature_2m_max", []),
            "temperature_min": daily.get("temperature_2m_min", []),
            "precipitation_sum": daily.get("precipitation_sum", []),
            "weather_codes": daily.get("weather_code", []),
            "wind_speed_max": daily.get("wind_speed_10m_max", [])
        }


@mcp.tool()
async def search_location(city_name: str) -> dict:
    """
    都市名から緯度・経度を検索します。

    Args:
        city_name: 都市名（例: Tokyo, Osaka, New York）

    Returns:
        都市の位置情報を含む辞書
    """
    url = "https://geocoding-api.open-meteo.com/v1/search"
    params = {
        "name": city_name,
        "count": 5,
        "language": "ja",
        "format": "json"
    }

    async with httpx.AsyncClient() as client:
        response = await client.get(url, params=params)
        response.raise_for_status()
        data = response.json()

        results = data.get("results", [])
        if not results:
            return {"error": f"City '{city_name}' not found"}

        locations = []
        for result in results:
            locations.append({
                "name": result.get("name"),
                "country": result.get("country"),
                "latitude": result.get("latitude"),
                "longitude": result.get("longitude"),
                "timezone": result.get("timezone"),
                "population": result.get("population")
            })

        return {
            "query": city_name,
            "count": len(locations),
            "locations": locations
        }


# HTTP app を作成（uvicorn用）
# デフォルトパスは "/mcp" で、JSON-RPC 2.0リクエストを受け付ける
app = mcp.http_app(path="/mcp", stateless_http=True, json_response=True)
