FROM node:22-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci --omit=dev
COPY *.mjs ./
# Install a minimal root with its signed package inventory for vulnerability scans.
RUN apk add --root /runtime --initdb --no-scripts --no-cache \
    --keys-dir /etc/apk/keys --repositories-file /etc/apk/repositories \
    musl libgcc libstdc++ ca-certificates-bundle alpine-release
FROM scratch
COPY --from=build /runtime/ /
COPY --from=build /usr/local/bin/node /usr/local/bin/node
COPY --from=build /app /app
WORKDIR /app
ENV PATH=/usr/local/bin
USER 1000:1000
CMD ["node","server.mjs"]
