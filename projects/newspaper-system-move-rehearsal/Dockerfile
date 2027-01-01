FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "aiohttp>=3.10"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 PYTHONUNBUFFERED=1
USER app
EXPOSE 8080
CMD ["python", "-m", "movedesk"]
