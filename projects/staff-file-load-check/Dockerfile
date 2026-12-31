FROM node:22-alpine AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM gradle:8.10-jdk21 AS build
WORKDIR /src
COPY build.gradle settings.gradle ./
COPY src/ src/
COPY --from=web /web/dist/ src/main/resources/static/
RUN gradle --no-daemon bootJar

FROM eclipse-temurin:21-jdk-noble AS jre
RUN jlink --add-modules java.base,java.desktop,java.instrument,java.logging,java.management,java.naming,java.security.jgss,java.sql,java.transaction.xa,jdk.crypto.ec,jdk.unsupported \
    --strip-debug --no-man-pages --no-header-files --compress zip-6 --output /jre

# Ubuntu's MySQL 8 and a trimmed Java 21, side by side in 384 MB.
FROM ubuntu:24.04
RUN apt-get update \
 && apt-get install -y --no-install-recommends mysql-server-core-8.0 \
 && rm -rf /var/lib/apt/lists/* /usr/share/doc /usr/share/man \
 && useradd --create-home --uid 1001 app
COPY --from=jre /jre /opt/jre
WORKDIR /app
COPY --from=build /src/build/libs/app.jar /app/app.jar
COPY start.sh /app/start.sh
ENV PORT=8080
USER app
RUN printf "CREATE DATABASE app;\nCREATE USER 'app'@'%%';\nGRANT ALL ON app.* TO 'app'@'%%';\n" > /tmp/init.sql \
 && /usr/sbin/mysqld --no-defaults --initialize-insecure --secure-file-priv=NULL --datadir=/home/app/db --innodb-redo-log-capacity=8M --init-file=/tmp/init.sql \
 && rm /tmp/init.sql
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
