FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir fastapi==0.115.6 uvicorn==0.34.0
COPY scripts/get_opa.py /tmp/get_opa.py
RUN python /tmp/get_opa.py /app/bin/opa && rm /tmp/get_opa.py
COPY app app
COPY policy policy
COPY terraform terraform
ENV PORT=8080
USER nobody
EXPOSE 8080
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080}"]
