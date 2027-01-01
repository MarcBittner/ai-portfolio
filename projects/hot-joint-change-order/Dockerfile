FROM python:3.11-slim
WORKDIR /app
COPY src/hotjoint ./hotjoint
USER 1000
ENV PORT=8080 PYTHONDONTWRITEBYTECODE=1
EXPOSE 8080
CMD ["python", "-m", "hotjoint"]
