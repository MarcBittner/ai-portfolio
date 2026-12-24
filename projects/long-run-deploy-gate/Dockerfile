FROM python:3.11-slim
WORKDIR /app
# The second command saves the HCL grammar. Without it the first check after a cold start takes seconds.
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "pyyaml>=6" "python-hcl2>=8.3,<9" \
    && python -c "from hcl2.parser import parser; parser()"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1
USER 1001
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "longrun.main:app", "--host", "0.0.0.0", "--port", "8080"]
