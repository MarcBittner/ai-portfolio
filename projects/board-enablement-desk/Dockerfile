FROM python:3.11-slim-bookworm AS native
RUN apt-get update && apt-get install -y --no-install-recommends gcc libc6-dev && rm -rf /var/lib/apt/lists/*
COPY native/hwmatch.c /tmp/hwmatch.c
RUN gcc -O2 -Wall -Wextra -Werror -o /tmp/hwmatch /tmp/hwmatch.c

FROM python:3.11-slim-bookworm
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7"
COPY --from=native /tmp/hwmatch /usr/local/bin/hwmatch
COPY src/ /app/src/
COPY web/ /app/web/
ENV PYTHONPATH=/app/src HWMATCH=/usr/local/bin/hwmatch PORT=8080
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn enable.app:app --host 0.0.0.0 --port ${PORT}"]
