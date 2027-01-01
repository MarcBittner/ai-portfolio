FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "ansible-core>=2.19,<2.20" "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "pyyaml>=6"
COPY src/ /app/src/
COPY ansible/ /app/ansible/
COPY start.sh /app/start.sh
ENV PYTHONPATH=/app/src PORT=8080 LANG=C.UTF-8 LC_ALL=C.UTF-8
USER app
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
