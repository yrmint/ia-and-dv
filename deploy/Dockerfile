# syntax=docker/dockerfile:1.7


# Общие зависимости

FROM python:3.12-slim AS deps

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY pyproject.toml uv.lock .python-version ./

RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-install-project --no-dev

# Исходники

FROM deps AS src

COPY . .

RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev


#	Taipy по умолчанию слушает 127.0.0.1, а изнутри пода сервер должен слушать 0.0.0.0

FROM src AS app

RUN printf 'HOST=0.0.0.0\nBASE_URL=/\n' > soc-dashboard/taipy.gui.env && \
    printf 'HOST=0.0.0.0\nBASE_URL=/\n' > ml-dashboard/taipy.gui.env && \
    printf 'HOST=0.0.0.0\nBASE_URL=/\n' > shap-dashboard/taipy.gui.env

RUN sed -i 's/\r$//' /app/deploy/entrypoint.sh && chmod +x /app/deploy/entrypoint.sh

EXPOSE 5001 5002 5003

ENTRYPOINT ["/app/deploy/entrypoint.sh"]

CMD ["soc"]
