FROM gradle:8.10-jdk21 AS build
WORKDIR /src
COPY build.gradle.kts settings.gradle.kts ./
COPY src/ src/
RUN gradle --no-daemon bootJar

FROM eclipse-temurin:21-jre
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends redis-server && rm -rf /var/lib/apt/lists/* \
 && useradd --uid 1001 app
WORKDIR /app
COPY --from=build /src/build/libs/app.jar /app/app.jar
USER app
ENV PORT=8080
EXPOSE 8080
CMD ["sh", "-c", "redis-server --daemonize yes --save '' --appendonly no --maxmemory 48mb --maxmemory-policy volatile-ttl --bind 127.0.0.1 --dir /tmp >/dev/null && exec java -Xmx160m -XX:+UseSerialGC -XX:TieredStopAtLevel=1 -Dserver.port=${PORT} -jar /app/app.jar"]
