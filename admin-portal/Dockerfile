# ===========================================================================
# BusPay Admin Portal — Multi-Stage Production Dockerfile
# ===========================================================================
# Stage 1: Build production SPA bundles using Vite
# Stage 2: Serve optimized assets via hardened Nginx Alpine
# ===========================================================================

# ---------------------------------------------------------------------------
# Stage 1 — Build Frontend Assets
# ---------------------------------------------------------------------------
FROM node:20-alpine AS builder

WORKDIR /app

# Install dependencies with caching
COPY package.json package-lock.json ./
RUN npm ci

# Copy source code and build
COPY . .
RUN npm run build

# ---------------------------------------------------------------------------
# Stage 2 — Production Web Server
# ---------------------------------------------------------------------------
FROM nginx:1.27-alpine AS runtime

# Copy custom Nginx reverse proxy configuration
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Copy compiled static assets from builder
COPY --from=builder /app/dist /usr/share/nginx/html

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
