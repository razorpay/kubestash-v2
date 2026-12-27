FROM python:3.9.10-alpine3.15

WORKDIR /app

RUN apk add --no-cache curl && \
    apk add netcat-openbsd

COPY *.sh ./

RUN chmod 755 /app/*.sh

# SBB autofix (T2): run as a non-root user (home /home/appuser); files added above stay root-owned
# SBB autofix (T2): the WORKDIR and the paths the app writes at start are owned by that user (non-recursive)
RUN addgroup -S -g 10001 appuser && adduser -S -D -u 10001 -G appuser -s /sbin/nologin appuser \
    && mkdir -p /app && chown 10001:10001 /app
USER 10001:10001
CMD ["/app/entrypoint.sh"]