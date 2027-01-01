FROM gradle:8.14-jdk21 AS build
WORKDIR /src
COPY settings.gradle build.gradle ./
COPY x12/build.gradle x12/gradle.lockfile x12/
COPY older-gateway/build.gradle older-gateway/gradle.lockfile older-gateway/
COPY newer-routes/build.gradle newer-routes/gradle.lockfile newer-routes/
COPY app/build.gradle app/gradle.lockfile app/
COPY x12/src/main x12/src/main
COPY older-gateway/src/main older-gateway/src/main
COPY newer-routes/src/main newer-routes/src/main
COPY app/src/main app/src/main
RUN gradle --no-daemon -q :app:installDist
# Only the Java modules the app loads, so the runtime stays small.
RUN jlink --add-modules java.base,java.logging,java.management,java.naming,java.sql,java.xml,jdk.httpserver \
  --strip-debug --no-man-pages --no-header-files --output /jre

# The base other demos on the host use, so it is stored once.
FROM python:3.11-slim-bookworm
COPY --from=build /jre /opt/java
COPY --from=build /src/app/build/install/app/lib /app/lib
WORKDIR /app
# The class archive is written by the Java that later reads it, and shortens the start.
RUN /opt/java/bin/java -XX:+UseSerialGC -XX:ArchiveClassesAtExit=app.jsa -cp "lib/*" demo.flow.app.Main --check
USER 10001
ENV PORT=8080
EXPOSE 8080
CMD ["/opt/java/bin/java", "-XX:SharedArchiveFile=app.jsa", "-XX:+UseSerialGC", "-XX:TieredStopAtLevel=1", "-Xmx96m", "-Xss512k", "-XX:MaxMetaspaceSize=72m", "-XX:ReservedCodeCacheSize=32m", "-XX:+ExitOnOutOfMemoryError", "-cp", "lib/*", "demo.flow.app.Main"]
