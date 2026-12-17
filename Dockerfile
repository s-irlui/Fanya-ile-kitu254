FROM node:24-bookworm-slim AS frontend
WORKDIR /source/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 DATABASE_PATH=/data/app.sqlite3
WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt && useradd -u 10001 -m app && mkdir /data && chown app:app /data
COPY backend/ backend/
COPY --from=frontend /source/frontend/dist frontend/dist
USER app
EXPOSE 3000
CMD ["gunicorn","--chdir","backend","--bind","0.0.0.0:3000","--workers","1","--threads","4","--timeout","120","--error-logfile","-","wsgi:create_app()"]
