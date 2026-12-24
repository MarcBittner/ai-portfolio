FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM gradle:8.10-jdk21 AS build
WORKDIR /src
COPY build.gradle settings.gradle ./
COPY src/main/ src/main/
RUN gradle --no-daemon bootJar && java -Djarmode=tools -jar build/libs/app.jar extract --destination /out

FROM eclipse-temurin:21-jre-noble
RUN apt-get update && apt-get install -y --no-install-recommends mariadb-server mosquitto && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY --from=build /out/ /app/
COPY --from=web /web/dist /app/web/dist
COPY start.sh mosquitto.conf /app/
ENV PORT=8080 WEB_DIST=/app/web/dist
USER app
RUN mariadb-install-db --no-defaults --datadir=/home/app/db --auth-root-authentication-method=normal --skip-test-db \
  --innodb-log-file-size=4M --innodb-undo-tablespaces=0 --innodb-autoextend-increment=1 --innodb-data-file-path=ibdata1:5M:autoextend >/dev/null \
  && rm -rf /home/app/db/sys
# A class archive from one real start: the JVM then maps its classes instead of loading them, which saves seconds and memory.
RUN JAVA_EXTRA=-XX:ArchiveClassesAtExit=/home/app/classes.jsa sh /app/start.sh & \
  for i in $(seq 120); do sleep 1; wget -qO- http://127.0.0.1:8080/health 2>/dev/null | grep -q '"ok"' && break; done; \
  wget -qO- "http://127.0.0.1:8080/api/night?evening=2027-03-13" >/dev/null && \
  wget -qO- --header="Content-Type: application/json" --post-data='{"evening":"2027-03-13"}' http://127.0.0.1:8080/api/repairs && \
  sleep 4 && pkill -TERM -x java && while pgrep -x java >/dev/null; do sleep 1; done; \
  pkill -x mariadbd; sleep 2; rm -rf /tmp/*; test -s /home/app/classes.jsa
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
