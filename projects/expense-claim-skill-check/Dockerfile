FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY requirements.lock /app/
RUN pip install --no-cache-dir -r requirements.lock
COPY src/ /app/src/
COPY plugin/ /app/plugin/
COPY versions/ /app/versions/
COPY runs/ /app/runs/
COPY evals/ /app/evals/
ENV PYTHONPATH=/app/src PORT=8080 PYTHONDONTWRITEBYTECODE=1
USER app
EXPOSE 8080
CMD ["python", "-m", "claimweb"]
