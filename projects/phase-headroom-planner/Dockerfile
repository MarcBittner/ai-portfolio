FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY engine.py server.py ./
COPY web/ web/
ENV PORT=8080
USER app
EXPOSE 8080
CMD ["python3", "-m", "server"]
