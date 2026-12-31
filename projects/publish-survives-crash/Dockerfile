# DIST=prebuilt takes dist/ from the context, so a small server does not have to compile.
ARG DIST=build

FROM node:22-bookworm-slim AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run typecheck && npm run build

FROM node:22-bookworm-slim AS deps
WORKDIR /app
COPY package*.json ./
RUN npm ci --omit=dev --no-audit --no-fund && npm cache clean --force >/dev/null 2>&1 \
 && cd node_modules && rm -rf webpack webpack-sources @swc swc-loader source-map-loader terser terser-webpack-plugin @webassemblyjs caniuse-lite memfs @jsonjoy.com es-module-lexer browserslist electron-to-chromium ajv ajv-formats ajv-keywords schema-utils @types enhanced-resolve && cd .. \
 && find node_modules -type f \( -name '*.map' -o -name '*.d.ts' -o -name '*.md' \) -delete \
 && find node_modules/@temporalio/core-bridge/releases -mindepth 1 -maxdepth 1 ! -name "$(uname -m)-unknown-linux-gnu" -exec rm -rf {} +

FROM scratch AS prebuilt
COPY dist /app/dist

FROM ${DIST} AS dist

FROM debian:bookworm-slim AS tools
ARG TEMPORAL=1.11.0
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl binutils \
 && curl -fsSL "https://github.com/temporalio/cli/releases/download/v${TEMPORAL}/temporal_cli_${TEMPORAL}_linux_$(dpkg --print-architecture).tar.gz" | tar -xz -C /usr/local/bin temporal \
 && cp /usr/local/bin/temporal /temporal && strip /temporal
COPY --from=deps /usr/local/bin/node /node
RUN strip /node

FROM debian:bookworm-slim
# The database never compiles queries here (jit=off) and is driven without the Debian wrapper scripts, so the compiler
# library and Perl are dropped.
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-15 \
 && rm -rf /usr/lib/*-linux-gnu/libLLVM* /usr/lib/llvm-* /usr/lib/postgresql/15/lib/llvmjit* /usr/lib/postgresql/15/lib/bitcode /var/lib/apt/lists/* /usr/share/doc /usr/share/man /var/lib/postgresql \
 && useradd -m -u 1001 app \
 && dpkg --purge --force-depends postgresql-common postgresql-client-common perl perl-modules-5.36 libperl5.36 ssl-cert >/dev/null 2>&1
COPY --from=tools /node /temporal /usr/local/bin/
WORKDIR /app
COPY --from=deps /app/node_modules node_modules
COPY --from=dist /app/dist dist
COPY package.json start.sh ./
ENV PORT=8080 NODE_ENV=production HOME=/home/app
USER app
RUN /usr/lib/postgresql/15/bin/initdb -D /home/app/pg -U app --auth=trust --no-sync --wal-segsize=1 >/dev/null
EXPOSE 8080
CMD ["sh", "start.sh"]
