FROM gradle:8.10-jdk21 AS build
WORKDIR /src
COPY build.gradle settings.gradle ./
COPY src/ src/
RUN gradle --no-daemon --max-workers=1 -Dorg.gradle.jvmargs="-Xmx320m -XX:MaxMetaspaceSize=128m" bootJar

FROM eclipse-temurin:21-jre-noble
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-16 && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY --from=build /src/build/libs/app.jar app.jar
COPY start.sh start.sh
USER app
RUN /usr/lib/postgresql/16/bin/initdb -D /home/app/pg -U app --auth=trust --no-sync --wal-segsize=1 >/dev/null
ENV PORT=8080
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
