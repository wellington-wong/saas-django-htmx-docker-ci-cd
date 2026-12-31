FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

# --- Stage 1: compile Tailwind (standalone binary, no Node) ---
FROM base AS css

ARG TARGETARCH
ARG TAILWIND_VERSION=v4.1.16
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*
RUN case "$TARGETARCH" in arm64) A=arm64 ;; *) A=x64 ;; esac \
    && curl -fsSL -o /usr/local/bin/tailwindcss \
       "https://github.com/tailwindlabs/tailwindcss/releases/download/${TAILWIND_VERSION}/tailwindcss-linux-${A}" \

    && chmod +x /usr/local/bin/tailwindcss
COPY static_src ./static_src
COPY templates ./templates
RUN mkdir -p static/css && tailwindcss -i static_src/input.css -o static/css/app.css --minify

# --- Stage 2: the app ---
FROM base AS app
LABEL org.opencontainers.image.source="https://github.com/OWNER/REPO"
COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt
COPY . .
COPY --from=css /app/static/css/app.css static/css/app.css
RUN SECRET_KEY=build-only DATABASE_URL=postgres://x:x@localhost/x \
    python manage.py collectstatic --noinput
RUN useradd --system --uid 1001 app && chown -R app /app
USER app
EXPOSE 8000
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", \

EXPOSE 8000
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", \

     "--workers", "3", "--worker-tmp-dir", "/dev/shm", "--access-logfile", "-"]