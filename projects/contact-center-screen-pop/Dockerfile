FROM gradle:8.10-jdk21 AS build
WORKDIR /src
COPY build.gradle.kts settings.gradle.kts ./
COPY src/ src/
RUN gradle --no-daemon bootJar

FROM eclipse-temurin:21-jre-noble
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-16 && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --uid 1001 app
RUN su app -c '/usr/lib/postgresql/16/bin/initdb -D /home/app/pg -U app --auth=trust --no-sync --wal-segsize=1' >/dev/null
WORKDIR /app
COPY --from=build /src/build/libs/app.jar /app/app.jar
COPY start.sh /app/start.sh
ENV PORT=8080
USER app
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
