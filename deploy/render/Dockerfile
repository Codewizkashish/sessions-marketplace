# One container for Render's free plan, where services can't reach each other
# privately. Django serves the built frontend. Build from the repository root.
FROM node:24-alpine AS frontend
WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ .
RUN npm run build

FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 FRONTEND_DIR=/frontend
WORKDIR /app
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ .
COPY --from=frontend /app/dist /frontend
RUN DEBUG=true python manage.py collectstatic --noinput \
    && useradd --system --uid 10001 app
USER app
ENTRYPOINT ["sh", "/app/entrypoint.sh"]
# One worker: it fits the memory, and rate limits are counted inside the process.
CMD ["sh", "-c", "exec gunicorn config.wsgi --bind 0.0.0.0:${PORT:-10000} --workers 1 --threads 8 --timeout 60 --no-control-socket --access-logfile - --access-logformat '%({x-forwarded-for}i)s \"%(r)s\" %(s)s %(L)ss'"]
