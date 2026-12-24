FROM gradle:8.10-jdk21 AS build
WORKDIR /src
COPY build.gradle settings.gradle gradle.lockfile ./
COPY src/main/ src/main/
RUN gradle --no-daemon --max-workers=1 -Dorg.gradle.jvmargs="-Xmx320m -XX:MaxMetaspaceSize=128m" bootJar

FROM eclipse-temurin:21-jre
RUN useradd --uid 1001 app
WORKDIR /app
COPY --from=build /src/build/libs/app.jar /tmp/app.jar
# Unpacked, with a class data archive from one trial start: a stopped demo then wakes in seconds.
RUN java -Djarmode=tools -jar /tmp/app.jar extract --destination /app && rm /tmp/app.jar \
 && java -XX:ArchiveClassesAtExit=/app/app.jsa -XX:+UseSerialGC -Dspring.context.exit=onRefresh -jar /app/app.jar
USER 1001
ENV PORT=8080
EXPOSE 8080
CMD ["java", "-XX:SharedArchiveFile=/app/app.jsa", "-Xmx72m", "-Xss512k", "-XX:MaxMetaspaceSize=112m", "-XX:ReservedCodeCacheSize=32m", "-XX:MaxDirectMemorySize=24m", "-Dio.netty.allocator.numHeapArenas=1", "-Dio.netty.allocator.numDirectArenas=1", "-Dio.netty.allocator.maxOrder=3", "-Dio.netty.eventLoopThreads=2", "-XX:+UseSerialGC", "-XX:TieredStopAtLevel=1", "-jar", "/app/app.jar"]
