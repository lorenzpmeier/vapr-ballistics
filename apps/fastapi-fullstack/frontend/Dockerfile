# ── Stage 1: base ─────────────────────────────────────────────────────────────
# Shared Alpine + Node 22 image. corepack activates the pnpm version that is
# pinned in the root package.json's "packageManager" field.
FROM node:22-alpine AS base
RUN corepack enable


# ── Stage 2: builder ──────────────────────────────────────────────────────────
# Installs dependencies and compiles the Next.js standalone bundle.
#
# Why no separate "deps" stage?
#   The classic deps → builder pattern copies node_modules between stages.
#   pnpm's default layout uses a virtual store with absolute symlinks, so those
#   copies break with "not found". Using --filter scopes the install to a
#   subdirectory, meaning node_modules lands at the package path rather than
#   /app/node_modules — same breakage. Merging install + build into one stage
#   sidesteps both problems while preserving Docker layer caching: the install
#   layers are only re-run when package.json or the lockfile changes.
#
# Why root package.json + pnpm-workspace.yaml?
#   The lockfile was generated from the monorepo root. The root package.json
#   carries a "pnpm.overrides" field that is baked into the lockfile. Without
#   it, pnpm --frozen-lockfile aborts with ERR_PNPM_LOCKFILE_CONFIG_MISMATCH.
#   pnpm-workspace.yaml is required for pnpm to recognise the workspace root.
#
# Why node-linker=hoisted?
#   With the default isolated layout, pnpm writes symlinks that point into a
#   .pnpm content-addressable store. Those absolute-path symlinks survive fine
#   in a single stage but would break if ever copied between stages. Hoisted
#   mode writes a flat node_modules tree (identical to npm) — no symlinks,
#   fully portable, and compatible with Next.js's module resolution.
#
# Why does standalone output server.js at a nested path?
#   node_modules is hoisted to /app (the workspace root), so Next.js detects
#   /app as the monorepo root and mirrors the project path inside the standalone
#   directory. The build output is therefore:
#     .next/standalone/
#       apps/fastapi-fullstack/frontend/   ← project path relative to /app
#         server.js
#         package.json
#       node_modules/                      ← traced shared deps
#   next.config.ts declares outputFileTracingRoot explicitly to make this
#   deterministic rather than relying on implicit monorepo root detection.
FROM base AS builder
RUN apk add --no-cache libc6-compat
WORKDIR /app

# Copy manifest files first so this layer is cached until they change.
COPY pnpm-lock.yaml pnpm-workspace.yaml package.json ./
COPY apps/fastapi-fullstack/frontend/package.json \
     ./apps/fastapi-fullstack/frontend/package.json

RUN echo "node-linker=hoisted" >> .npmrc && \
    pnpm install --frozen-lockfile

# Copy source after install so code changes don't bust the install cache.
COPY apps/fastapi-fullstack/frontend/ ./apps/fastapi-fullstack/frontend/

# Run build from the frontend directory so Next.js resolves next.config.ts,
# tsconfig.json, and all relative imports from the correct project root.
WORKDIR /app/apps/fastapi-fullstack/frontend

# Set production mode so any config that gates on NODE_ENV behaves correctly.
ENV NODE_ENV=production
# Uncomment to disable Next.js anonymous telemetry during the build step.
# ENV NEXT_TELEMETRY_DISABLED=1

RUN pnpm run build


# ── Stage 3: runner ───────────────────────────────────────────────────────────
# Minimal production image. Only the standalone server bundle and pre-rendered
# static assets are copied in — no source, no node_modules.
#
# Path layout after copying standalone to /app:
#   /app/
#     apps/fastapi-fullstack/frontend/
#       server.js          ← CMD target
#       package.json
#     node_modules/        ← traced deps (shared)
#
# Static assets and public files must be placed alongside server.js so the
# Next.js standalone server can resolve them relative to its working directory.
FROM base AS runner
WORKDIR /app

ENV NODE_ENV=production
# Disable Next.js telemetry at runtime.
ENV NEXT_TELEMETRY_DISABLED=1

# Run as a non-root system user for least-privilege container security.
RUN addgroup --system --gid 1001 nodejs
RUN adduser --system --uid 1001 nextjs

# Copy the full standalone bundle — server.js lands at the monorepo-relative
# project path: /app/apps/fastapi-fullstack/frontend/server.js
COPY --from=builder --chown=nextjs:nodejs \
     /app/apps/fastapi-fullstack/frontend/.next/standalone ./

# Static assets must sit next to server.js inside the project subdirectory.
COPY --from=builder --chown=nextjs:nodejs \
     /app/apps/fastapi-fullstack/frontend/.next/static \
     ./apps/fastapi-fullstack/frontend/.next/static

# Public assets must also be co-located with server.js.
COPY --from=builder --chown=nextjs:nodejs \
     /app/apps/fastapi-fullstack/frontend/public \
     ./apps/fastapi-fullstack/frontend/public

USER nextjs

EXPOSE 3000
ENV PORT=3000

# server.js lives at the project-relative path within the standalone bundle.
WORKDIR /app/apps/fastapi-fullstack/frontend
CMD ["node", "server.js"]
