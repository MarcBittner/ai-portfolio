FROM eclipse-temurin:21-jdk AS build
WORKDIR /src
COPY src/ src/
RUN mkdir out out-test \
 && javac -Xlint:all -d out $(find src/main/java -name '*.java') \
 && cp src/main/resources/* out/ \
 && javac -cp out -d out-test src/test/java/lab/Tests.java \
 && java -cp out:out-test lab.Tests

FROM eclipse-temurin:21-jre
RUN useradd --uid 1001 app
WORKDIR /app
COPY --from=build /src/out /app
USER app
ENV PORT=8080
EXPOSE 8080
CMD ["sh", "-c", "exec java -Xmx140m -XX:+UseSerialGC -cp /app lab.Server"]
