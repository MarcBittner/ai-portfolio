FROM python:3.12-alpine
RUN adduser -D -u 10001 app
WORKDIR /srv
COPY server.py /srv/server.py
COPY site /srv/site
USER 10001
ENV PORT=8080
EXPOSE 8080
CMD ["python", "/srv/server.py"]
