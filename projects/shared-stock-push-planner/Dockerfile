FROM php:8.3-cli-alpine
RUN printf 'memory_limit=48M\nmax_execution_time=30\ndisplay_errors=Off\nlog_errors=On\nexpose_php=Off\npost_max_size=1M\n' > /usr/local/etc/php/conf.d/app.ini
WORKDIR /app
COPY src/ src/
COPY sample/ sample/
COPY public/ public/
ENV PORT=8080 PHP_CLI_SERVER_WORKERS=3
USER nobody
EXPOSE 8080
CMD ["sh", "-c", "exec php -S 0.0.0.0:${PORT} -t public public/index.php"]
