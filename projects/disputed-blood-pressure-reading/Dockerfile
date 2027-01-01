FROM python:3.11-slim
WORKDIR /app
COPY pyproject.toml ./
COPY src/ src/
RUN pip install --no-cache-dir . && python -m compileall -q /usr/local/lib/python3.11/site-packages >/dev/null
RUN useradd --create-home --uid 1001 app
ENV PORT=8080 MALLOC_ARENA_MAX=2 PYTHONUNBUFFERED=1
USER app
EXPOSE 8080
CMD ["python", "-m", "heldreading.app"]
