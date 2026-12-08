FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --disable-pip-version-check -r requirements.txt \
    && groupadd --system supplyflow \
    && useradd --no-log-init --system --gid supplyflow supplyflow \
    && install -d -o supplyflow -g supplyflow /data
ENV SUPPLYFLOW_DB_PATH=/data/supplyflow.db
COPY --chown=supplyflow:supplyflow app ./app
USER supplyflow
EXPOSE 8006
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8006"]
