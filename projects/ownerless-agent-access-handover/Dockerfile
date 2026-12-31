FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY pyproject.toml requirements.lock ./
COPY src/ src/
RUN pip install --no-cache-dir -c requirements.lock . && rm -rf build
USER app
ENV PORT=8080
EXPOSE 8080
CMD ["python", "-m", "agenthandover"]
