FROM gradle:8.10-jdk21 AS build
WORKDIR /src
COPY build.gradle settings.gradle ./
COPY src/ src/
RUN gradle --no-daemon --max-workers=1 -Dorg.gradle.jvmargs="-Xmx320m -XX:MaxMetaspaceSize=128m" bootJar -x test

FROM eclipse-temurin:21-jre
RUN useradd --uid 1001 app
WORKDIR /app
COPY --from=build /src/build/libs/app.jar /app/app.jar
USER app
ENV PORT=8080
EXPOSE 8080
CMD ["sh", "-c", "exec java -Xmx150m -Xss512k -XX:MaxMetaspaceSize=96m -XX:ReservedCodeCacheSize=32m -XX:+UseSerialGC -XX:TieredStopAtLevel=1 -Dserver.port=${PORT} -jar /app/app.jar"]
