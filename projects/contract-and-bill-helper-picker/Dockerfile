FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7"
COPY src/helperpick/ /app/helperpick/
ENV PYTHONDONTWRITEBYTECODE=1 PORT=8080
USER 1001
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "helperpick.app:app", "--host", "0.0.0.0", "--port", "8080"]
