FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7"
COPY src/paygate /app/paygate
ENV PORT=8080
RUN useradd --uid 1001 app
USER app
EXPOSE 8080
CMD ["python", "-m", "paygate"]
