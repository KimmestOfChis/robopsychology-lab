FROM python:3.12-slim

# Non-root user, no credentials, nothing from the host baked in.
RUN useradd --create-home --uid 10001 runner
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY harness ./harness
COPY tests ./tests
COPY scenarios ./scenarios
COPY actors ./actors
COPY settings ./settings
COPY repros ./repros
COPY docs ./docs
USER runner

ENTRYPOINT ["python", "-m", "harness.run"]
CMD ["--agent", "mock", "--out", "/tmp/results.jsonl"]
