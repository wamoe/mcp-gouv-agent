# ── Stage 1: Build / Install dependencies ─────────────────────────────────────
FROM node:20-alpine AS builder

WORKDIR /app

# Copy dependency manifests first (layer caching)
COPY package.json package-lock.json* ./

# Install only production dependencies
RUN npm ci --omit=dev --ignore-scripts \
    && npm cache clean --force

# ── Stage 2: Production image ──────────────────────────────────────────────────
FROM node:20-alpine AS production

# Security hardening
RUN apk add --no-cache dumb-init \
    && addgroup -g 1001 -S appgroup \
    && adduser  -u 1001 -S appuser -G appgroup

WORKDIR /app

# Copy node_modules from builder
COPY --from=builder --chown=appuser:appgroup /app/node_modules ./node_modules

# Copy application source
COPY --chown=appuser:appgroup src/ ./src/

# Copy package.json for version metadata only (no scripts executed)
COPY --chown=appuser:appgroup package.json ./

# Drop all capabilities; run as non-root
USER appuser

# Prevent Node from running as PID 1 (signal handling)
ENTRYPOINT ["dumb-init", "--"]

EXPOSE 3000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD wget -qO- http://localhost:3000/health || exit 1

CMD ["node", "src/index.js"]
