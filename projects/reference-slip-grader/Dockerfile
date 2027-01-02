FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 PYTHONDONTWRITEBYTECODE=1
# The count of the grader's mistakes is made once, here, from fixed seeds.
RUN python -m refslip.count
USER app
EXPOSE 8080
CMD ["python", "-m", "refslip"]
