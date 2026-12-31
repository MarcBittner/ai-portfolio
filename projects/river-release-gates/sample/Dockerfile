FROM cgr.dev/chainguard/python@sha256:eab23edc9a9c42351600f625c2270b784dd114dc90af8f0ae3ec37436f9f6af9
WORKDIR /app
COPY hydro/ hydro/
COPY data/ data/
COPY lambda_handler.py .
USER 65532
ENTRYPOINT ["python", "-c", "import lambda_handler, json; print(json.dumps(lambda_handler.handler({})))"]
