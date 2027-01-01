FROM python:3.11-slim AS wheel
COPY tool/ /tool/
RUN pip wheel --no-cache-dir --no-deps -w /dist /tool

FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY src/ /app/src/
COPY tool/ /app/tool/
COPY paid/ /app/paid/
COPY --from=wheel /dist /app/dist
ENV PYTHONPATH=/app/src PORT=8080 TOOL_DIR=/app/tool PAID_DIR=/app/paid DIST_DIR=/app/dist
USER app
EXPOSE 8080
CMD ["python", "-m", "freeorpaid"]
