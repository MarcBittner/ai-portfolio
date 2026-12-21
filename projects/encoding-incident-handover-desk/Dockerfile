FROM eclipse-temurin:21-jdk AS build
WORKDIR /src
COPY src/ src/
RUN mkdir -p out && javac -d out $(find src/main/java -name '*.java') \
 && cp -r src/main/resources/static out/static \
 && javac -cp out -d out-test src/test/java/desk/TriageTest.java && java -cp out:out-test desk.TriageTest

FROM eclipse-temurin:21-jre
RUN useradd --uid 1001 app
WORKDIR /app
COPY --from=build /src/out /app
USER app
ENV PORT=8080
EXPOSE 8080
CMD ["sh", "-c", "exec java -Xmx96m -XX:+UseSerialGC -XX:TieredStopAtLevel=1 -cp /app desk.Server"]
