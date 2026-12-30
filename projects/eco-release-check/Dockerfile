FROM python:3.11-slim
WORKDIR /app
COPY src/eco_check ./eco_check
USER 1000
ENV PORT=8080
EXPOSE 8080
CMD ["python", "-m", "eco_check"]
