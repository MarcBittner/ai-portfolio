# The page is built ahead of time and committed under src/callprep/static, so no Node is needed here.
FROM python:3.11-slim-bookworm
# The JIT compiler, Perl and extra locales are over a third of the package and nothing here uses them.
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-15 && rm -rf /var/lib/apt/lists/* \
    /usr/lib/*-linux-gnu/libLLVM* /usr/lib/*-linux-gnu/libz3* /usr/lib/postgresql/15/lib/bitcode \
    /usr/lib/postgresql/15/lib/llvmjit* /usr/share/i18n /usr/share/perl /usr/share/perl5 /usr/lib/*-linux-gnu/perl
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "psycopg[binary,pool]>=3.2"
COPY src/ /app/src/
COPY start.sh /app/start.sh
ENV PYTHONPATH=/app/src PORT=8080
USER app
RUN /usr/lib/postgresql/15/bin/initdb -D /home/app/pg -U app --auth=trust -E UTF8 --locale=C.UTF-8 --no-sync --wal-segsize=1 >/dev/null
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
