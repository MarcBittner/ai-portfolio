FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir --disable-pip-version-check -r requirements.txt
COPY src/shortlist/__init__.py src/shortlist/fetch_model.py /app/src/shortlist/
ENV PYTHONPATH=/app/src
RUN python -m shortlist.fetch_model /app/model
COPY src/ /app/src/
COPY eval/briefs.json /app/eval/briefs.json
# The posts' vectors and the 30-brief measure are made once, here.
RUN python -m shortlist.build /app/creators.db /app/model /app/eval/briefs.json
ENV PORT=8080 MODEL_DIR=/app/model DATABASE_FILE=/app/creators.db
USER app
EXPOSE 8080
CMD ["python", "-m", "shortlist"]
