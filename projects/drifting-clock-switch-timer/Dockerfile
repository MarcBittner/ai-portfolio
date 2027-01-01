FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "jsonschema>=4.18" "referencing>=0.30"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 PYTHONDONTWRITEBYTECODE=1
# The 200 made-up evenings are run once here, and the page shows the date.
RUN python -m clocktimer.evenings
USER app
EXPOSE 8080
CMD ["python", "-m", "clocktimer"]
