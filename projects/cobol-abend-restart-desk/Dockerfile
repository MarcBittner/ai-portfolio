FROM python:3.11-slim AS cobol
RUN apt-get update && apt-get install -y --no-install-recommends gnucobol3 gcc libc6-dev && rm -rf /var/lib/apt/lists/*
COPY cobol/ /build/
RUN sh /build/build.sh /out/bin
# The programs need the COBOL runtime and what it links to, but not the compiler.
RUN mkdir /out/lib && ldd /out/bin/released/PAYPOST | awk '$3 ~ /^\// && $3 !~ /\/(libc|libm)\.so/ {print $3}' | xargs -I{} cp -L {} /out/lib/

FROM cobol AS test
WORKDIR /app
COPY requirements-dev.lock .
RUN pip install --no-cache-dir -r requirements-dev.lock
COPY . .
ENV COBOL_BIN=/out/bin PYTHONDONTWRITEBYTECODE=1
CMD ["sh", "-ec", "ruff check --no-cache src tests; pytest -q -p no:cacheprovider"]

FROM python:3.11-slim
WORKDIR /app
COPY requirements.lock .
RUN pip install --no-cache-dir -r requirements.lock
COPY --from=cobol /out/bin /app/cobol/bin
COPY --from=cobol /out/lib /app/cobol/lib
COPY cobol/released /app/cobol/released
COPY cobol/changed /app/cobol/changed
COPY cobol/copybooks /app/cobol/copybooks
COPY src/ /app/src/
ENV PYTHONPATH=/app/src COBOL_BIN=/app/cobol/bin COBOL_LIB=/app/cobol/lib PYTHONDONTWRITEBYTECODE=1
USER nobody
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "restartdesk.main:app", "--host", "0.0.0.0", "--port", "8080"]
