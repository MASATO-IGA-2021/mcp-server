# Weather MCP Server Dockerfile
# FastMCPサーバーをHTTPサーバーとして起動

FROM python:3.12-slim

WORKDIR /app

# uvのインストール
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# プロジェクトファイルをコピー
COPY pyproject.toml uv.lock ./
COPY src/weather_mcp.py ./src/weather_mcp.py

# 依存関係のインストール
RUN uv sync --frozen --no-dev

# ポート公開
EXPOSE 8000

# uvicornでMCPサーバーを起動（HTTP transport）
CMD ["uv", "run", "uvicorn", "src.weather_mcp:app", "--host", "0.0.0.0", "--port", "8000"]
