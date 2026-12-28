FROM python:3.12-slim@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76
ADD copilot.tgz /opt/
COPY fixture.py /opt/fixture.py
RUN mkdir -p /member/work && chown -R 10001:10001 /member
ENV HOME=/member COPILOT_HOME=/member/.copilot COPILOT_OFFLINE=true \
    COPILOT_PROVIDER_BASE_URL=http://127.0.0.1:8181/v1 COPILOT_MODEL=gpt-4.1 \
    COPILOT_PROVIDER_TYPE=openai COPILOT_PROVIDER_WIRE_API=completions \
    COPILOT_PROVIDER_MAX_PROMPT_TOKENS=32768 COPILOT_PROVIDER_MAX_OUTPUT_TOKENS=512
USER 10001:10001
WORKDIR /member/work
ENTRYPOINT ["python", "-u", "/opt/fixture.py"]
