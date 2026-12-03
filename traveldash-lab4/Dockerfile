FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home --uid 10001 travel
COPY --chown=travel:travel . .
USER travel
EXPOSE 8000
CMD ["sh", "start-hosting.sh"]
