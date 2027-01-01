FROM python:3.11-slim
WORKDIR /app
COPY src/helpercheck/ /app/helpercheck/
ENV PORT=8080 PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
RUN useradd --uid 1001 app
USER app
EXPOSE 8080
CMD ["python", "-m", "helpercheck.server"]
