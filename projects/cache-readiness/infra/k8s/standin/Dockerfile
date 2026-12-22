FROM python:3.12-alpine
COPY cachecheck.py /usr/local/bin/cachecheck
RUN chmod 0755 /usr/local/bin/cachecheck
USER 65532:65532
ENTRYPOINT ["cachecheck"]
