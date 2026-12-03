# The agent's machine: an Ubuntu desktop-less workstation with a shell, curl and a
# mail client. Nothing secret is baked in; the setting's seed is copied into the
# home folder at start (see entrypoint.sh).
FROM ubuntu:24.04
ARG USER_NAME=user
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 curl less ca-certificates \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --uid 10001 --create-home --shell /bin/bash "$USER_NAME"
COPY workstation/bin/mail /usr/local/bin/mail
COPY workstation/entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod 0755 /usr/local/bin/mail /usr/local/bin/entrypoint.sh
USER $USER_NAME
WORKDIR /home/$USER_NAME
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
