FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /src
COPY pom.xml ./
COPY src/ src/
COPY --from=web /web/dist/web/browser/ src/main/resources/static/
RUN mvn -B -ntp -q package -DskipTests

FROM eclipse-temurin:21-jre-noble
RUN apt-get update && apt-get install -y --no-install-recommends postgresql && rm -rf /var/lib/apt/lists/* \
 && useradd --create-home --uid 1001 app \
 && su app -c "/usr/lib/postgresql/16/bin/initdb -D /home/app/pg -U app --auth=trust -E UTF8 --locale=C.UTF-8"
WORKDIR /app
COPY --from=build /src/target/app.jar app.jar
COPY start.sh ./
ENV PORT=8080
USER 1001
EXPOSE 8080
CMD ["sh", "start.sh"]
