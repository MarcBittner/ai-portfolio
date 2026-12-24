FROM python:3.12-slim-trixie
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-17 && rm -rf /var/lib/apt/lists/*
ENV PATH=/usr/lib/postgresql/17/bin:$PATH
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir . && install -d -o postgres -g postgres /opt/pg
COPY start.sh ./
USER postgres
RUN initdb -D /opt/pg --auth=trust >/dev/null \
 && pg_ctl -D /opt/pg -o "-c listen_addresses='' -k /tmp" -w start >/dev/null \
 && python -m settlement_report_desk.db \
 && pg_ctl -D /opt/pg -w stop >/dev/null
EXPOSE 8080
CMD ["sh", "start.sh"]
