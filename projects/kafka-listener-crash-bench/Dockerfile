FROM gradle:8.10-jdk21 AS build
WORKDIR /src
COPY build.gradle.kts settings.gradle.kts ./
COPY src/ src/
RUN gradle --no-daemon -q bootJar && java -Djarmode=tools -jar build/libs/app.jar extract --destination /out

FROM eclipse-temurin:21-jre-noble
RUN apt-get update && apt-get install -y --no-install-recommends postgresql && rm -rf /var/lib/apt/lists/* \
 && useradd --create-home --uid 1001 app \
 && su app -c "/usr/lib/postgresql/16/bin/initdb -D /home/app/pg -U app --auth=trust -E UTF8 --locale=C.UTF-8"
WORKDIR /app
COPY --from=build --chown=app /out/ ./
COPY start.sh ./
RUN chown app /app
USER 1001
# One start during the build writes an archive of the loaded classes, which halves the start after a pause.
RUN CDS=write sh start.sh && test -s app.jsa && rm -rf /tmp/pg
ENV PORT=8080
EXPOSE 8080
CMD ["sh", "start.sh"]
