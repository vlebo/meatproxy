# syntax=docker/dockerfile:1

# ---- deps: install from the lockfile ----
FROM node:24-alpine@sha256:0b019592717d952c939500c73f855a8441f7b6d0b9ad4b4cdcaf086c7de477c4 AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund

# ---- build ----
FROM deps AS build
COPY . .
ARG SITE_URL=https://meatproxy.space
ARG PUBLIC_GITHUB_URL=
ARG PUBLIC_SITE_NAME=MeatProxy
# '/' for standalone, '/haas' when served next to the community app
ARG BASE_PATH=/
ENV SITE_URL=$SITE_URL PUBLIC_GITHUB_URL=$PUBLIC_GITHUB_URL PUBLIC_SITE_NAME=$PUBLIC_SITE_NAME BASE_PATH=$BASE_PATH
RUN npm run build && npm prune --omit=dev --no-audit --no-fund

# ---- runtime: only what the server needs ----
FROM node:24-alpine@sha256:0b019592717d952c939500c73f855a8441f7b6d0b9ad4b4cdcaf086c7de477c4 AS runtime
# Alpine security fixes newer than the base image, and no npm (never used at runtime; its bundled libraries get flagged).
RUN apk upgrade --no-cache && apk add --no-cache tini \
  && rm -rf /usr/local/lib/node_modules/npm /usr/local/lib/node_modules/corepack /usr/local/bin/npm /usr/local/bin/npx /usr/local/bin/corepack
ARG BASE_PATH=/
ENV BASE_PATH=$BASE_PATH
WORKDIR /app
ENV NODE_ENV=production HOST=0.0.0.0 PORT=4321
# Owned by root: the server can read its code but not change it.
COPY --from=build /app/package.json /app/THIRD_PARTY_NOTICES ./
COPY --from=build /app/node_modules ./node_modules
COPY --from=build /app/dist ./dist
COPY --from=build /app/server.mjs ./
USER node
EXPOSE 4321
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD node -e "fetch('http://127.0.0.1:'+(process.env.PORT||4321)+process.env.BASE_PATH.replace(/\/$/,'')+'/api/v1/health').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"
# tini forwards SIGTERM so `docker stop` shuts the server down promptly
ENTRYPOINT ["/sbin/tini", "--"]
CMD ["node", "./server.mjs"]
