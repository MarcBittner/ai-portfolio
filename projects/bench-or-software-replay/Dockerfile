# The flight computers' code is compiled here; the running image has no compiler.
FROM python:3.11-slim AS computers
RUN apt-get update && apt-get install -y --no-install-recommends gcc libc6-dev && rm -rf /var/lib/apt/lists/*
COPY c/ /c/
RUN mkdir /out && for f in /c/build_*.c; do gcc -O2 -Wall -Werror -shared -fPIC -o "/out/$(basename "$f" .c).so" "$f"; done

FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "spacepackets>=0.24"
COPY src/ /app/src/
COPY --from=computers /out /app/lib
ENV PYTHONPATH=/app/src FC_LIB_DIR=/app/lib PORT=8080 PYTHONDONTWRITEBYTECODE=1
USER app
EXPOSE 8080
CMD ["python", "-m", "benchreplay"]
