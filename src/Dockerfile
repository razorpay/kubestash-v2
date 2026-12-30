# Globals and input args
FROM python:3.9.10-alpine3.15

WORKDIR /app

RUN pip3 install --upgrade pip

RUN apk add --no-cache gcc && \
    apk add libc-dev && \
    apk add build-base && \
    apk add libffi-dev

COPY requirements.txt ./

RUN pip3 install -r requirements.txt

# Install our code
COPY func_timeout/ ./func_timeout/
COPY *.py ./
COPY prom/ ./prom/
RUN chmod a+x /app/main.py

ENV PYTHONWARNINGS=ignore

# SBB autofix (T2): run as a non-root user (home /home/appuser); files added above stay root-owned
# SBB autofix (T2): the WORKDIR and the paths the app writes at start are owned by that user (non-recursive)
RUN addgroup -S -g 10001 appuser && adduser -S -D -u 10001 -G appuser -s /sbin/nologin appuser \
    && mkdir -p /app /app/prom && chown 10001:10001 /app /app/prom /app/prom/status
USER 10001:10001
# Setup our entrypoint command to run on docker run
CMD [ "python", "-u", "./main.py" ]
