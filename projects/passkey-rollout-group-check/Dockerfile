FROM python:3.11-slim
WORKDIR /app
COPY src/ /app/src/
RUN useradd --uid 1001 app
ENV PYTHONPATH=/app/src PORT=8080 PYTHONDONTWRITEBYTECODE=1
USER app
EXPOSE 8080
CMD ["python", "-m", "rolloutcheck"]
