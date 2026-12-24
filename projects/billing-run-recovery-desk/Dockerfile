FROM golang:1.24-bookworm AS build
WORKDIR /src
COPY go.mod main.go ./
COPY internal ./internal
COPY sample ./sample
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /desk .

FROM ruby:3.3-slim
WORKDIR /app
ENV BUNDLE_FROZEN=1 BUNDLE_WITHOUT=test PORT=8080 GOMEMLIMIT=96MiB
COPY Gemfile Gemfile.lock ./
RUN bundle install && useradd --create-home --uid 1001 app
COPY rating ./rating
COPY --from=build /desk /app/desk
USER app
EXPOSE 8080
CMD ["/app/desk"]
