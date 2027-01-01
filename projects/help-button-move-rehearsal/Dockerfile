FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080
# All 120 turns of the way back and the checker's figures, saved with their input's check sum.
RUN python -m buttonmove.turns
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn buttonmove.api:app --host 0.0.0.0 --port ${PORT:-8080}"]
