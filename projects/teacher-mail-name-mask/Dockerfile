FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PYTHONPATH=/app/src PORT=8080 OMP_NUM_THREADS=1
WORKDIR /app
COPY requirements.lock ./
# The same RUN drops the packages' own tests, which never run here.
RUN pip install --require-hashes -r requirements.lock \
 && cd /usr/local/lib/python3.11/site-packages \
 && find . -type d -name tests -prune -exec rm -rf {} + \
 && python -m compileall -q .
COPY src/ ./src/
RUN useradd --create-home --uid 1001 app
USER app
EXPOSE 8080
CMD ["python", "-m", "mailmask"]
