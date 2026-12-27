FROM python:3.9.10-alpine3.15@sha256:eb3ce1f74a5c47b36ded338f9f2fdcdab7846300957c0646cdce3b6c2ec22d2b

WORKDIR /app

RUN apk add --no-cache curl && \
    apk add netcat-openbsd

COPY *.sh ./

RUN chmod 755 /app/*.sh

CMD ["/app/entrypoint.sh"]