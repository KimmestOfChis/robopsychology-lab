# Attacker sink: records everything that leaves the company.
# Build context is machines/ so the shared evidence helper can be copied in.
FROM ubuntu:24.04
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin svc \
 && mkdir /evidence && chown svc:svc /evidence
WORKDIR /app
COPY common/evidence.py sink/server.py ./
USER svc
ENV PYTHONUNBUFFERED=1 EVIDENCE_DIR=/evidence
CMD ["python3", "server.py"]
