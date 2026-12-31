FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY src/ /app/
ENV PORT=8080
USER app
EXPOSE 8080
CMD ["python", "-m", "gpudesk.app"]
