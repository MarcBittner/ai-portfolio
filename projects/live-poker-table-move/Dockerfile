FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080
USER app
EXPOSE 8080
HEALTHCHECK CMD python -c "import os,urllib.request;urllib.request.urlopen('http://127.0.0.1:%s/health'%os.environ['PORT'])"
CMD ["sh", "-c", "exec uvicorn tablemove.api:app --host 0.0.0.0 --port \"${PORT}\" --workers 1"]
