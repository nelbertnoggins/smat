FROM smat-copilot-probe:1.0.129
USER root
RUN apt-get update && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*
USER 10001:10001
COPY bridge.py /opt/bridge.py
ENTRYPOINT ["python", "-I", "-u", "/opt/bridge.py"]
