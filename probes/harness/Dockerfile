FROM python:3.12-slim@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76
RUN apt-get update && apt-get install -y --no-install-recommends git gh ca-certificates curl jq \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt /tmp/
RUN pip install --no-cache-dir -r /tmp/requirements.txt nodejs-wheel-binaries==24.19.0 \
    && ln -s /usr/local/lib/python3.12/site-packages/nodejs_wheel/bin/node /usr/local/bin/node \
    && node --version
ADD copilot.tgz /opt/
RUN ln -s /opt/package/copilot /usr/local/bin/copilot \
    && groupadd -g 10001 smat && useradd -u 10001 -g smat -d /smat-home smat \
    && install -d -o smat -g smat -m 0700 /smat-home /work
WORKDIR /opt/smat
COPY smat smat
COPY third_party third_party
COPY probes probes
COPY SKILL.md .github/skills/smat/SKILL.md
RUN printf '%s\n' '#!/bin/sh' 'cd /opt/smat || exit 1' 'exec python -m smat "$@"' > /usr/local/bin/smat && chmod 755 /usr/local/bin/smat
ENV HOME=/smat-home PYTHONDONTWRITEBYTECODE=1 GH_NO_UPDATE_NOTIFIER=1 GH_PROMPT_DISABLED=1
USER 10001:10001
ENTRYPOINT ["python", "-u", "-m", "probes.harness.scenario"]
