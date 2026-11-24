# Both base digests identify multi-platform official images (amd64 and arm64).
FROM node:24-bookworm-slim@sha256:dc26ae92c9fb15cf6b1d63e20f0944b2efe0f115b20e00be48fb23fceb061c54 AS node

FROM node AS build
WORKDIR /app/frontend
COPY frontend/index.html frontend/favicon.svg ./
COPY frontend/src/*.js frontend/src/*.css ./src/
COPY frontend/scripts/build.mjs ./scripts/build.mjs
RUN node scripts/build.mjs

# Separate batch image: dependencies are installed at build time, not on startup.
FROM python:3.12-slim-bookworm@sha256:935c3c5b12357a7e10caa9c1e6ca5692344d97cf229832ef584be2cec9fc03df AS prepare
RUN apt-get update && apt-get install -y --no-install-recommends libstdc++6 git \
    && rm -rf /var/lib/apt/lists/*
COPY --from=node /usr/local/bin/node /usr/local/bin/node
WORKDIR /app
COPY experiments/predictor/requirements.txt ./experiments/predictor/requirements.txt
RUN python -m pip install --no-cache-dir -r experiments/predictor/requirements.txt
COPY experiments/predictor/*.py ./experiments/predictor/
COPY experiments/predictor/results/gps_model.json experiments/predictor/results/gps_wind_model.json experiments/predictor/results/report.json ./experiments/predictor/results/
COPY experiments/predictor/results/gradient_boosting_model.json experiments/predictor/results/gradient_boosting_report.json ./experiments/predictor/results/
COPY sail_data/*.py ./sail_data/
COPY frontend/index.html frontend/favicon.svg frontend/package.json frontend/package-lock.json frontend/playwright.reproduction.config.mjs ./frontend/
COPY frontend/src/*.js frontend/src/*.css ./frontend/src/
COPY frontend/config/*.json ./frontend/config/
COPY frontend/scripts/*.py frontend/scripts/*.mjs ./frontend/scripts/
COPY frontend/tests/reproduction.e2e.mjs ./frontend/tests/reproduction.e2e.mjs
COPY requirements-dev.txt ./
ARG SAIL_RELEASE=development
LABEL org.opencontainers.image.revision=$SAIL_RELEASE
ENV PYTHONUTF8=1 PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
# reproduce.py builds the UI; the batch image only writes its own build and /data.
RUN mkdir -p /data && chmod 1777 /app/frontend /data
USER 1000:1000
ENTRYPOINT ["python", "frontend/scripts/reproduce.py", "--skip-install"]

FROM node AS web
WORKDIR /app
ARG SAIL_RELEASE=development
LABEL org.opencontainers.image.revision=$SAIL_RELEASE
ENV NODE_ENV=production PORT=8080 SAIL_HOST=0.0.0.0 SAIL_DATA_DIR=/data SAIL_REVIEWS_DIR=/reviews SAIL_RELEASE=$SAIL_RELEASE
COPY --from=build /app/frontend/dist ./frontend/dist
COPY frontend/src/*.js frontend/src/*.css ./frontend/src/
COPY frontend/scripts/serve.mjs frontend/scripts/library_api.mjs frontend/scripts/review_api.mjs frontend/scripts/health_api.mjs frontend/scripts/check_health.mjs frontend/scripts/verify_library.mjs ./frontend/scripts/
COPY deployment/start.sh ./deployment/start.sh
USER node
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=5s --start-period=10s --retries=3 \
    CMD ["node", "frontend/scripts/check_health.mjs"]
ENTRYPOINT ["sh", "deployment/start.sh"]
