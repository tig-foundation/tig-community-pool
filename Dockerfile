# One image for all of the pool's programs: the API, the four collectors and
# the coordinator. Each compose service runs it with its own command.
#
# Release builds use exactly the tagged tree as the build context:
#   git archive "$POOL_TAG" | docker build --build-arg POOL_COMMIT="$(git rev-list -n1 "$POOL_TAG")" -t <name>:<commit> -
FROM python:3.12.16-slim-trixie@sha256:5e2bdb1b0d542d5039cffb8181c65930093949194a65c365dfb1b0fe13a4fa5b

# Logs go straight to `docker logs`; no .pyc files are written into the image
# or the read-only container filesystem.
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# The pool's own account, with fixed numbers, and the folders it writes to.
# Compose mounts a Docker volume on each folder; the first time an empty
# volume is mounted, Docker gives it the folder's owner and permissions, so
# the server needs no pool account and no folders of its own. Each spool is
# readable by the pool account only; nginx reads the website files.
RUN groupadd --system --gid 10001 tigcomm \
 && useradd --system --uid 10001 --gid 10001 --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin tigcomm \
 && install -d -m 0700 -o 10001 -g 10001 /var/lib/innopool-v2-mainnet/spool/blocks \
      /var/lib/innopool-v2-mainnet/spool/reports /var/lib/innopool-v2-mainnet/spool/funding \
      /var/lib/innopool-v2-mainnet/spool/custody /var/lib/innopool-v2-mainnet/spool/starter-credit \
 && install -d -m 0755 -o 10001 -g 10001 /opt/innopool-v2-mainnet/web

# Add-ons first, in their own layer: rebuilding after a code change reuses
# this layer unless the requirements themselves changed.
COPY pool_manager/requirements-v2.txt /tmp/requirements-v2.txt
RUN pip install -r /tmp/requirements-v2.txt && rm /tmp/requirements-v2.txt

# The release, at the same path as a systemd installation's release folder.
ARG POOL_COMMIT
RUN test -n "$POOL_COMMIT" || { echo "build with --build-arg POOL_COMMIT=<full commit>" >&2; exit 1; }
WORKDIR /opt/innopool-v2-mainnet/releases/${POOL_COMMIT}
COPY pool_manager pool_manager
COPY tools tools
COPY deploy deploy
RUN echo "$POOL_COMMIT" > BUILD_COMMIT && chmod -R u=rwX,go=rX .
LABEL org.opencontainers.image.revision=${POOL_COMMIT}

# Never run as root: every pool program runs as the image's own account.
USER 10001:10001

# Like the units' UMask=0077: every file a program creates (spool evidence,
# locks) is readable by the pool account only. The wrapper sets that, then
# hands over to the service's own command.
ENTRYPOINT ["/bin/sh", "-c", "umask 077 && exec \"$@\"", "--"]
