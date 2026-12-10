# syntax=docker/dockerfile:1
FROM node:24-trixie-slim@sha256:dba4ec110a0d6a2f5c030319586a231e634325e344b80577e25f9cbf303aa6f7 AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
# Astro bakes `site` (canonical links, og:url, sitemap) into the build; setting SITE_URL at runtime changes nothing.
ARG SITE_URL=https://meatproxy.space
ENV SITE_URL=$SITE_URL
RUN npm run build && npm prune --omit=dev

FROM node:24-trixie-slim@sha256:dba4ec110a0d6a2f5c030319586a231e634325e344b80577e25f9cbf303aa6f7 AS runtime
# Debian security fixes newer than the base image, and no npm: the server never installs at runtime, and npm's bundled
# libraries are what image scans flag.
RUN apt-get update && apt-get -y upgrade && apt-get install -y --no-install-recommends tini && rm -rf /var/lib/apt/lists/* \
  && rm -rf /usr/local/lib/node_modules/npm /usr/local/lib/node_modules/corepack /usr/local/bin/npm /usr/local/bin/npx /usr/local/bin/corepack
ENV NODE_ENV=production HOST=0.0.0.0 PORT=4321
WORKDIR /app
# Owned by root: the server can read its code but not change it.
COPY --from=build /app/dist ./dist
COPY --from=build /app/node_modules ./node_modules
COPY --from=build /app/package.json /app/THIRD_PARTY_NOTICES ./
USER node
EXPOSE 4321
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s CMD node -e "fetch('http://127.0.0.1:4321/robots.txt').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"
# tini forwards SIGTERM: node as PID 1 ignores it, so every `docker stop` would wait 10 s and then kill mid-request
ENTRYPOINT ["/usr/bin/tini", "--"]
CMD ["node", "./dist/server/entry.mjs"]
