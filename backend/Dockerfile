# backend/Dockerfile
FROM python:3.12-slim-bookworm

ARG DEBIAN_FRONTEND=noninteractive
ARG TARGETARCH

SHELL ["/bin/bash", "-o", "pipefail", "-c"]

# System libs + fonts + tools (add bzip2 for micromamba .tar.bz2)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgraphite2-3 \
    libharfbuzz0b \
    libfontconfig1 \
    fontconfig \
    fonts-lmodern \
    ca-certificates \
    curl \
    xz-utils \
    bzip2 \
 && rm -rf /var/lib/apt/lists/*

# Install micromamba and Tectonic from conda-forge (works on amd64 & arm64)
ENV MAMBA_ROOT_PREFIX=/opt/conda
RUN set -eux; \
    case "${TARGETARCH:-$(uname -m)}" in \
      amd64|x86_64) MAMBA_URL="https://micro.mamba.pm/api/micromamba/linux-64/latest";; \
      arm64|aarch64) MAMBA_URL="https://micro.mamba.pm/api/micromamba/linux-aarch64/latest";; \
      *) echo "Unsupported arch: ${TARGETARCH:-$(uname -m)}" && exit 1;; \
    esac; \
    curl -Ls "$MAMBA_URL" | tar -xj -C /usr/local/bin --strip-components=1 bin/micromamba; \
    /usr/local/bin/micromamba create -y -p "$MAMBA_ROOT_PREFIX" -c conda-forge tectonic=0.15.0; \
    ln -s "$MAMBA_ROOT_PREFIX/bin/tectonic" /usr/local/bin/tectonic; \
    tectonic --version; \
    rm -rf "$MAMBA_ROOT_PREFIX/pkgs"

# Cache dir so Tectonic doesn't redownload packages each run
ENV TECTONIC_CACHE_DIR=/usr/local/share/tectonic-cache
RUN mkdir -p "$TECTONIC_CACHE_DIR"

# App runtime env
ENV PYTHONUNBUFFERED=1 \
    UVICORN_HOST=0.0.0.0 \
    UVICORN_PORT=8000

WORKDIR /app

# Python deps first (better layer caching)
COPY backend/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

# App code + LaTeX templates
COPY backend/app /app/app
COPY latex_template /app/latex_template

# Writable storage (artifacts + sqlite db)
RUN mkdir -p /app/storage/user_data/artifacts /app/storage/db \
 && chmod -R 775 /app/storage

 # Warm Tectonic cache by compiling a tiny doc that pulls in the same packages
RUN printf '%s\n' '\documentclass[letterpaper,11pt]{article}' \
                  '\usepackage[empty]{fullpage}' \
                  '\usepackage{titlesec}' \
                  '\usepackage{enumitem}' \
                  '\usepackage[hidelinks]{hyperref}' \
                  '\usepackage{tabularx}' \
                  '\usepackage[T1]{fontenc}' \
                  '\usepackage[english]{babel}' \
                  '\usepackage{lmodern}' \
                  '\begin{document}Warmup\end{document}' > /tmp/warmup.tex \
 && tectonic /tmp/warmup.tex -o /tmp --chatter minimal \
 && rm -f /tmp/warmup.*

EXPOSE 8000

CMD ["uvicorn", "app.api:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
