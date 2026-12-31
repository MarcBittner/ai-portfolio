FROM gradle:8.10-jdk21 AS build
WORKDIR /src
COPY build.gradle.kts settings.gradle.kts ./
COPY src/ src/
RUN gradle --no-daemon bootJar

FROM eclipse-temurin:21-jre-alpine
RUN adduser -D -u 1001 app
WORKDIR /app
COPY --from=build /src/build/libs/app.jar /app/app.jar
RUN java -Djarmode=tools -jar app.jar extract --destination x \
 && cd x && java -XX:ArchiveClassesAtExit=app.jsa -Dspring.context.exit=onRefresh -jar app.jar && chmod -R a+rX /app
USER app
WORKDIR /app/x
ENV PORT=8080
EXPOSE 8080
CMD ["sh", "-c", "exec java -XX:SharedArchiveFile=app.jsa -Xmx96m -Xss512k -XX:MaxMetaspaceSize=96m -XX:ReservedCodeCacheSize=32m -XX:+UseSerialGC -XX:TieredStopAtLevel=1 -Dserver.port=${PORT} -jar app.jar"]
