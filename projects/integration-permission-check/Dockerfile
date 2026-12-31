FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY pyproject.toml /app/
COPY src/ /app/src/
RUN pip install --no-cache-dir . && rm -rf /app/build /app/src/*.egg-info
ENV PORT=8080
USER app
EXPOSE 8080
CMD ["python", "-m", "permcheck"]
