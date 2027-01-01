# The tables and the comparison are worked out here, once for each definition of a member.
FROM python:3.11-slim AS build
WORKDIR /app
COPY requirements-build.lock ./
RUN pip install --no-cache-dir -r requirements-build.lock
COPY src/ /app/src/
RUN PYTHONPATH=/app/src OMP_NUM_THREADS=1 python -m birthcheck.build

# The running image only serves the page and the three results.
FROM python:3.11-slim
WORKDIR /app
COPY requirements.lock ./
RUN pip install --no-cache-dir -r requirements.lock && useradd --uid 1001 app
COPY --from=build /app/src/birthcheck/__init__.py /app/src/birthcheck/__main__.py /app/src/birthcheck/api.py /app/src/birthcheck/results.json /app/src/birthcheck/
COPY --from=build /app/src/birthcheck/static/ /app/src/birthcheck/static/
ENV PYTHONPATH=/app/src PYTHONUNBUFFERED=1 PORT=8080
USER app
EXPOSE 8080
CMD ["python", "-m", "birthcheck"]
