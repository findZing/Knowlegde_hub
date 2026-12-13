FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json* pnpm-lock.yaml* ./
RUN if [ -f pnpm-lock.yaml ]; then corepack enable && pnpm install --frozen-lockfile; \
    elif [ -f package-lock.json ]; then npm ci; \
    else npm install; fi

FROM node:22-alpine AS builder
WORKDIR /app
ARG NEXT_PUBLIC_API_BASE_URL
ARG NEXT_PUBLIC_MCP_PUBLIC_URL
ARG NEXT_PUBLIC_SSE_RECONNECT_BASE_MS
ARG NEXT_PUBLIC_SSE_RECONNECT_MAX_MS
ENV NEXT_PUBLIC_API_BASE_URL=${NEXT_PUBLIC_API_BASE_URL}
ENV NEXT_PUBLIC_MCP_PUBLIC_URL=${NEXT_PUBLIC_MCP_PUBLIC_URL}
ENV NEXT_PUBLIC_SSE_RECONNECT_BASE_MS=${NEXT_PUBLIC_SSE_RECONNECT_BASE_MS}
ENV NEXT_PUBLIC_SSE_RECONNECT_MAX_MS=${NEXT_PUBLIC_SSE_RECONNECT_MAX_MS}
ENV NEXT_TELEMETRY_DISABLED=1
COPY --from=deps /app/node_modules ./node_modules
COPY . .
RUN npm run build

FROM node:22-alpine AS runner
WORKDIR /app
ARG FRONTEND_PORT
ARG FRONTEND_HOST
ENV NODE_ENV=production
ENV NEXT_TELEMETRY_DISABLED=1
ENV PORT=${FRONTEND_PORT}
ENV HOSTNAME=${FRONTEND_HOST}
COPY --from=builder /app/.next/standalone ./
COPY --from=builder /app/.next/static ./.next/static
COPY --from=builder /app/public ./public
EXPOSE ${FRONTEND_PORT}
CMD ["node", "server.js"]
