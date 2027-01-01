FROM python:3.11-slim
WORKDIR /app
COPY requirements.lock ./
RUN pip install --no-cache-dir -c requirements.lock fastapi uvicorn python-docx
COPY src/ src/
ENV PYTHONPATH=/app/src PORT=8080
USER 1001
EXPOSE 8080
CMD ["python", "-m", "instrcheck"]
