FROM gradle:8.14-jdk21 AS build
WORKDIR /src
COPY settings.gradle build.gradle gradle.lockfile ./
COPY claims-app/ claims-app/
COPY claims-upgrade/ claims-upgrade/
COPY src/ src/
RUN gradle --no-daemon installDist
RUN jlink --add-modules java.base,java.logging,java.management,java.naming,java.net.http,java.sql,java.xml,jdk.crypto.ec,jdk.httpserver,jdk.unsupported \
    --strip-debug --no-header-files --no-man-pages --output /runtime

FROM python:3.11-slim
RUN useradd --uid 1001 app
WORKDIR /app
COPY --from=build /runtime /opt/java
COPY --from=build /src/build/install/ldap-to-token-rights-check/lib/ lib/
COPY --from=build /src/build/claims/ claims/
# The map is read from these files while the app runs.
COPY claims-app/ claims-app/
COPY claims-upgrade/ claims-upgrade/
COPY skills/ skills/
ENV PORT=8080 APP_HOME=/app CLAIMS_JARS=/app/claims
USER app
EXPOSE 8080
CMD ["/opt/java/bin/java", "-Xms16m", "-Xmx128m", "-Xss512k", "-XX:+UseSerialGC", "-XX:TieredStopAtLevel=1", "-cp", "/app/lib/*", "app.Server"]
