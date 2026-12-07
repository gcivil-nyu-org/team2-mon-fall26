FROM node:22.20.0-bookworm-slim AS agent-build
WORKDIR /agent
COPY agent-service/package.json agent-service/package-lock.json ./
RUN npm ci --omit=dev --ignore-scripts --no-audit --no-fund

FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends build-essential default-libmysqlclient-dev pkg-config libstdc++6 \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY --from=agent-build /usr/local/bin/node /usr/local/bin/node
COPY --from=agent-build /usr/local/lib/node_modules/npm /usr/local/lib/node_modules/npm
RUN ln -s /usr/local/lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm
RUN useradd --create-home app \
    && mkdir -p /app/staticfiles \
    && chown app:app /app/staticfiles
COPY --chown=app:app . .
COPY --from=agent-build --chown=app:app /agent/node_modules /app/agent-service/node_modules
RUN sed -i 's/\r$//' /app/docker-entrypoint.sh && chmod +x /app/docker-entrypoint.sh
USER app
EXPOSE 8000
ENTRYPOINT ["/app/docker-entrypoint.sh"]
