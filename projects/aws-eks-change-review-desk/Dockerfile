FROM gradle:8.10-jdk21 AS build
WORKDIR /src
COPY build.gradle settings.gradle ./
COPY src/ src/
RUN gradle --no-daemon --max-workers=1 -Dorg.gradle.jvmargs="-Xmx320m -XX:MaxMetaspaceSize=128m" bootJar -x test

FROM eclipse-temurin:21-jre
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY --from=build /src/build/libs/app.jar /app/app.jar
ENV PORT=8080
USER app
EXPOSE 8080
CMD ["java", "-Xmx128m", "-XX:+UseSerialGC", "-XX:TieredStopAtLevel=1", "-jar", "/app/app.jar"]
