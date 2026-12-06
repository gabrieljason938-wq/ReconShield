# syntax=docker/dockerfile:1
# ==============================================================================
# ReconShield Platform — Frontend Multi-Stage Dockerfile
# Development target: Vite live reload dev server on port 5173
# Production target: Optimized static asset build served by Nginx on port 80
# ==============================================================================

# ------------------------------------------------------------------------------
# Stage 1: Base Dependencies
# ------------------------------------------------------------------------------
FROM node:22-alpine AS base

WORKDIR /app

# Install dependency manifests
COPY package.json package-lock.json ./

# Install npm dependencies deterministically
RUN npm install --legacy-peer-deps --force

# ------------------------------------------------------------------------------
# Stage 2: Development (Used by docker compose for live development startup)
# ------------------------------------------------------------------------------
FROM base AS development

ENV NODE_ENV=development

# Copy full frontend source code
COPY . .

EXPOSE 5173

# Healthcheck probing Vite dev server
HEALTHCHECK --interval=10s --timeout=5s --start-period=15s --retries=5 \
    CMD wget -q --spider http://localhost:5173/ || exit 1

CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0", "--port", "5173"]

# ------------------------------------------------------------------------------
# Stage 3: Build Production Assets
# ------------------------------------------------------------------------------
FROM base AS build

# Build arguments for build-time environment variable injection
ARG VITE_API_BASE_URL=/api/v1
ARG VITE_USE_MOCK=false
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}
ENV VITE_USE_MOCK=${VITE_USE_MOCK}

COPY . .

RUN npm run build

# ------------------------------------------------------------------------------
# Stage 4: Production Web Server
# ------------------------------------------------------------------------------
FROM nginx:alpine AS production

# Copy compiled SPA static artifacts
COPY --from=build /app/dist /usr/share/nginx/html

# Copy Nginx SPA reverse proxy configuration
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80

HEALTHCHECK --interval=10s --timeout=5s --start-period=5s --retries=3 \
    CMD wget -q --spider http://localhost:80/ || exit 1

CMD ["nginx", "-g", "daemon off;"]

