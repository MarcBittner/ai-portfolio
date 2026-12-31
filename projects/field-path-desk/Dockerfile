FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir fastapi==0.115.6 uvicorn==0.34.0
COPY src/fieldpath fieldpath
ENV PORT=8080
USER nobody
EXPOSE 8080
CMD ["sh", "-c", "uvicorn fieldpath.main:app --host 0.0.0.0 --port ${PORT:-8080}"]
