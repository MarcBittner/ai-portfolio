FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY src/ src/
COPY data/ data/
COPY golden/ golden/
COPY semantic/ semantic/
COPY dbt/models/ dbt/models/
RUN useradd --uid 1001 app
USER app
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1 PORT=8080
EXPOSE 8080
CMD ["python", "-m", "loangate"]
