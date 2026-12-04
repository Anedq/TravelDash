FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt \
    && python -m pip check \
    && python -c "import django, psycopg, psycopg2; print('PostgreSQL adapters installed:', psycopg.__version__, psycopg2.__version__)" \
    && useradd --create-home --uid 10001 travel
COPY --chown=travel:travel . .
RUN install -d -m 0755 -o travel -g travel /app/staticfiles
USER travel
EXPOSE 8000
CMD ["sh", "start-hosting.sh"]
