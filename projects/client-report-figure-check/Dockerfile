FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY src/ /app/src/
ENV PYTHONPATH=/app/src
USER app
EXPOSE 8080
CMD ["python", "-m", "reportcheck"]
