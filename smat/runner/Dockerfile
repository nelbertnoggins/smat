FROM python:3.12-slim@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76
RUN apt-get update && apt-get install -y --no-install-recommends git build-essential ripgrep \
    && rm -rf /var/lib/apt/lists/*
COPY guest.py /guest.py
USER 10001:10001
ENTRYPOINT ["/usr/bin/sleep","330"]
