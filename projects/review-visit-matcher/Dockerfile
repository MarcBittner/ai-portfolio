FROM gradle:8.10-jdk21 AS build
WORKDIR /src
COPY build.gradle.kts settings.gradle.kts ./
COPY src/main/ src/main/
RUN gradle --no-daemon bootJar

FROM eclipse-temurin:21-jre
RUN apt-get update && apt-get install -y --no-install-recommends postgresql && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY --from=build /src/build/libs/app.jar /app/app.jar
COPY start.sh /app/start.sh
RUN ln -s "$(ls -d /usr/lib/postgresql/*/bin)" /app/pgbin
ENV PG_BIN=/app/pgbin PORT=8080
USER app
RUN "$PG_BIN/initdb" -D /home/app/pg -U app --auth=trust --no-sync --wal-segsize=1 >/dev/null
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
