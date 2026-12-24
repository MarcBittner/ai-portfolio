FROM gradle:8.10-jdk21 AS build
WORKDIR /src
COPY build.gradle.kts settings.gradle.kts ./
COPY src/main/ src/main/
RUN gradle --no-daemon installDist

FROM eclipse-temurin:21-jre-noble
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends postgresql-16 && rm -rf /var/lib/apt/lists/* \
    && useradd --uid 1001 --create-home app
ENV PATH="/usr/lib/postgresql/16/bin:$PATH" PGDATA=/home/app/pgdata PORT=8080
COPY src/main/resources/seed.sql start.sh /app/
RUN chmod 755 /app/start.sh && chmod 644 /app/seed.sql
USER app
# The sample data is loaded here so that a cold start does not spend a minute generating it.
RUN initdb -U postgres --auth=trust >/dev/null \
    && pg_ctl -w -o "-k /tmp -c listen_addresses=''" start \
    && psql -q -h /tmp -U postgres -v ON_ERROR_STOP=1 -f /app/seed.sql >/dev/null \
    && pg_ctl -w stop
COPY --from=build /src/build/install/sensor-trend-triage/lib /app/lib
EXPOSE 8080
CMD ["/app/start.sh"]
