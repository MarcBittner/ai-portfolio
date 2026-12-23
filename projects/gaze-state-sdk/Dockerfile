FROM python:3.11-slim-bookworm AS build
RUN apt-get update && apt-get install -y --no-install-recommends g++ libc6-dev
WORKDIR /app
COPY pyproject.toml setup.py ./
COPY cpp/ cpp/
COPY src/ src/
RUN pip wheel --no-cache-dir --no-deps -w /wheels .

FROM python:3.11-slim-bookworm
RUN useradd --create-home --uid 1001 app
COPY --from=build /wheels /wheels
RUN pip install --no-cache-dir /wheels/*.whl && rm -rf /wheels
ENV PORT=8080
USER app
EXPOSE 8080
CMD ["sh", "-c", "uvicorn gazestate.api:app --host 0.0.0.0 --port \"${PORT}\" --workers 1"]
