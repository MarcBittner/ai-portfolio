FROM node:22-slim AS web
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
RUN gradle --no-daemon --max-workers=1 -Dorg.gradle.jvmargs="-Xmx320m -XX:MaxMetaspaceSize=128m" bootJar -x test

FROM eclipse-temurin:21-jre
RUN apt-get update && apt-get install -y --no-install-recommends postgresql && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY --from=build /src/build/libs/app.jar /app/app.jar
COPY start.sh /app/start.sh
ENV PORT=8080
USER app
RUN /usr/lib/postgresql/*/bin/initdb -D /home/app/pg -U app --auth=trust --no-sync --wal-segsize=1 >/dev/null
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
