FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.11.11 /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
COPY src ./src
RUN uv sync --locked --no-dev --no-editable && useradd --system tokenwise && install -d -o tokenwise /data
USER tokenwise
ENV PATH="/app/.venv/bin:$PATH" TOKENWISE_USAGE_DB=/data/usage.db
EXPOSE 8000
CMD ["uvicorn", "tokenwise.api:app", "--host", "0.0.0.0", "--port", "8000"]
