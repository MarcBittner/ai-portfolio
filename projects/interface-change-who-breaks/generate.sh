#!/bin/sh
# Rebuilds gen/, the client code for each version of the file a team program is built from.
# Needs buf, protoc-gen-go v1.36.12 and protoc-gen-go-grpc v1.6.2 on PATH.
set -e
cd "$(dirname "$0")"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
for pair in v1:v1 v2:v2 v3:current renamed:rename_removed retyped:type_removed; do
  out=${pair%:*}
  mkdir -p "$tmp/$out/connection/v1"
  sed "s#/gen/[a-z0-9]*;#/gen/$out;#" "protos/${pair#*:}/connection/v1/connection.proto" >"$tmp/$out/connection/v1/connection.proto"
  buf generate "$tmp/$out" --template '{"version":"v2","plugins":[
    {"local":"protoc-gen-go","out":"gen/'"$out"'","opt":"paths=source_relative"},
    {"local":"protoc-gen-go-grpc","out":"gen/'"$out"'","opt":"paths=source_relative"}]}'
done
