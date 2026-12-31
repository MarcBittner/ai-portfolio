FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY requirements.lock /tmp/
# The two token libraries go beside the app, so the folder runs on a shared Python server.
RUN grep -vE '^(authlib|joserfc)==' /tmp/requirements.lock > /tmp/base.txt \
 && pip install --no-cache-dir -r /tmp/base.txt \
 && pip install --no-cache-dir --no-deps --target /app $(grep -E '^(authlib|joserfc)==' /tmp/requirements.lock | cut -d' ' -f1)
COPY src/agenthandover/ agenthandover/
USER app
ENV PORT=8080
EXPOSE 8080
CMD ["python", "-m", "agenthandover"]
