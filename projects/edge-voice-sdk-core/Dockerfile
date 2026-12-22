FROM python:3.11-slim-bookworm AS build
RUN apt-get update && apt-get install -y --no-install-recommends g++ libc6-dev libssl-dev g++-aarch64-linux-gnu libc6-dev-arm64-cross
WORKDIR /app
COPY include/ include/
COPY src/ src/
COPY abi/ abi/
COPY tools/ tools/
COPY build.sh ./
RUN ./build.sh && python tools/package.py dist

FROM python:3.11-slim-bookworm
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "cryptography>=42"
COPY src/evsdkdemo/ src/evsdkdemo/
COPY abi/ abi/
COPY --from=build /app/build/ build/
COPY --from=build /app/dist/ dist/
ENV PYTHONPATH=/app/src EVSDK_BUILD=/app/build EVSDK_DIST=/app/dist EVSDK_ABI=/app/abi PORT=8080
USER app
EXPOSE 8080
HEALTHCHECK CMD python -c "import os,urllib.request;urllib.request.urlopen('http://127.0.0.1:%s/health'%os.environ['PORT'])"
CMD ["sh", "-c", "uvicorn evsdkdemo.api:app --host 0.0.0.0 --port \"${PORT}\" --workers 1"]
