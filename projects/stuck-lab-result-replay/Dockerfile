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
RUN gradle --no-daemon installDist
RUN jlink --no-header-files --no-man-pages --strip-debug --compress zip-6 \
  --add-modules java.base,java.logging,java.management,java.naming,java.security.jgss,java.security.sasl,java.sql,java.transaction.xa,jdk.crypto.ec,jdk.httpserver,jdk.unsupported \
  --output /jre

FROM apache/kafka-native:4.1.1 AS kafka

FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-17 \
  && rm -rf /var/lib/apt/lists/* /usr/lib/*-linux-gnu/libLLVM* /usr/lib/postgresql/17/lib/bitcode
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY --from=build /jre /opt/java
COPY --from=kafka /opt/kafka/kafka.Kafka /opt/kafka/kafka.Kafka
COPY --from=kafka /etc/kafka/docker/log4j2.yaml /opt/kafka/defaults/log4j2.yaml
COPY container/server.properties /opt/kafka/defaults/server.properties
COPY container/log4j2.yaml /opt/kafka/console.yaml
COPY --from=build /src/build/install/stuck-lab-result-replay/lib /app/lib
COPY --from=web /web/dist/web/browser /app/web
COPY start.sh /app/start.sh
ENV PORT=8080 WEB_DIST=/app/web
USER app
RUN /usr/lib/postgresql/17/bin/initdb -D /home/app/pg -U app --auth=trust --no-sync --wal-segsize=16 >/dev/null
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
