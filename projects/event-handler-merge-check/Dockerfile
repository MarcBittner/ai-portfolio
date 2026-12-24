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

# A JDK, not a JRE: the bench reads Java with the parser of the compiler.
FROM eclipse-temurin:21-jdk
RUN useradd --uid 1001 app
WORKDIR /app
COPY --from=build /src/build/libs/app.jar /app/app.jar
USER 1001
ENV PORT=8080
EXPOSE 8080
CMD ["sh", "-c", "exec java -Xmx110m -Xss512k -XX:MaxMetaspaceSize=96m -XX:ReservedCodeCacheSize=32m -XX:+UseSerialGC -XX:TieredStopAtLevel=1 -Dserver.port=${PORT} -jar /app/app.jar"]
