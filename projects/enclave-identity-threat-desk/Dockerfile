FROM gradle:8.10-jdk21 AS build
WORKDIR /app
COPY . .
RUN gradle --no-daemon installDist

FROM eclipse-temurin:21-jre
COPY --from=build /app/build/install/enclave-identity-threat-desk /opt/desk
USER 10001
ENV PORT=8080
EXPOSE 8080
CMD ["/opt/desk/bin/enclave-identity-threat-desk"]
