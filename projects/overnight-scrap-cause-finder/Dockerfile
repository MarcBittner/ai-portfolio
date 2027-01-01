FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY requirements.lock pyproject.toml ./
RUN pip install --no-cache-dir -r requirements.lock
COPY src/ ./src/
RUN pip install --no-cache-dir --no-deps .
COPY start.sh ./
ENV PORT=8080
USER app
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
