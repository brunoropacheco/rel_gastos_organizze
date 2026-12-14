FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# Instalar uv, cron e limpar cache do apt
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl ca-certificates cron \
    && curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR="/usr/local/bin" sh \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml README.md ./
RUN uv pip install --system --no-cache .

COPY . .

# Tornar o script de entrypoint executável
RUN chmod +x /app/entrypoint.sh

# Configurar o crontab (UTC)
# 0 10 = 07:00 BRT
# 0 1  = 22:00 BRT
# 30 * = sincronização Pluggy horária (minuto 30), sem Telegram
RUN echo "0 10 * * * root cd /app && /usr/local/bin/python -m src.scripts.run_cron >> /var/log/cron.log 2>&1" > /etc/cron.d/copiloto-cron \
    && echo "0 1 * * * root cd /app && /usr/local/bin/python -m src.scripts.run_cron >> /var/log/cron.log 2>&1" >> /etc/cron.d/copiloto-cron \
    && echo "30 * * * * root cd /app && /usr/local/bin/python -m src.scripts.run_cron --sync-only >> /var/log/cron.log 2>&1" >> /etc/cron.d/copiloto-cron \
    && echo "" >> /etc/cron.d/copiloto-cron \
    && chmod 0644 /etc/cron.d/copiloto-cron

# Definir o entrypoint
ENTRYPOINT ["/app/entrypoint.sh"]

# Expose port
EXPOSE 8000

CMD ["sh", "-c", "alembic upgrade head && uvicorn src.app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
