FROM python:3.11-slim
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir . && rm -rf build src
# The same merge, on the processor that will serve it: a build that gets one night wrong fails.
RUN python -m changeload.random_nights
RUN useradd --create-home --uid 1001 app
USER app
ENV PORT=8080
EXPOSE 8080
CMD ["python", "-m", "changeload"]
