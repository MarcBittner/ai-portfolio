FROM mongo:8.0
RUN apt-get update && apt-get install -y --no-install-recommends python3 python3-venv \
 && rm -rf /var/lib/apt/lists/* \
 && python3 -m venv /opt/venv \
 && /opt/venv/bin/pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "pymongo>=4.8"
COPY src/ /app/src/
COPY start.sh /app/start.sh
ENV PYTHONPATH=/app/src \
    PORT=8080
USER mongodb
EXPOSE 8080
ENTRYPOINT ["bash", "/app/start.sh"]
CMD []
