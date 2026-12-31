FROM node:22-bookworm-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build && npm prune --omit=dev

# The server alone, with the libraries it was built against: the mysql image also carries a 570 MB shell.
FROM mysql:8.4 AS mysql
RUN set -e; mkdir -p /out/opt/mysql/lib; cp /usr/sbin/mysqld /out/opt/mysql/; \
    ldd /usr/sbin/mysqld /usr/lib64/mysql/plugin/*.so | awk '$2 == "=>" && $3 ~ /^\// {print $3} $1 ~ /ld-linux/ {print $1}' \
    | sort -u | xargs -I{} cp -L {} /out/opt/mysql/lib/; \
    rm -rf /usr/lib64/mysql/plugin/debug; cp -a --parents /usr/lib64/mysql /usr/share/mysql-8.4 /etc/my.cnf /out/

FROM node:22-bookworm-slim
RUN groupadd --system --gid 999 mysql && useradd --system --uid 999 --gid 999 --home-dir /var/lib/mysql --no-create-home mysql
COPY --from=mysql /out/ /
RUN printf '#!/bin/sh\nexec %s --library-path /opt/mysql/lib:/usr/lib64/mysql/private /opt/mysql/mysqld --basedir=/usr --lc-messages-dir=/usr/share/mysql-8.4 --plugin-dir=/usr/lib64/mysql/plugin "$@"\n' "$(echo /opt/mysql/lib/ld-linux*)" > /usr/local/bin/mysqld \
 && chmod 755 /usr/local/bin/mysqld && mkdir -p /etc/mysql/conf.d /var/lib/mysql /var/lib/mysql-files /var/run/mysqld \
 && chown mysql:mysql /var/lib/mysql /var/lib/mysql-files /var/run/mysqld
WORKDIR /app
COPY --from=build /app/package.json ./
COPY --from=build /app/node_modules ./node_modules
COPY --from=build /app/dist ./dist
COPY start.sh ./
# The empty data directory is prepared once here so a small host starts quickly.
RUN mkdir /opt/seed && chown mysql:mysql /opt/seed \
 && mysqld --initialize-insecure --user=mysql --datadir=/opt/seed --innodb-redo-log-capacity=8M
USER mysql
ENV PORT=8080
EXPOSE 8080
ENTRYPOINT []
CMD ["sh", "/app/start.sh"]
