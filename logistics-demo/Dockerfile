FROM node:22-bookworm-slim AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
ARG NEXT_PUBLIC_AIREC_DASHBOARD_URL=http://localhost:5173
ENV NEXT_PUBLIC_AIREC_DASHBOARD_URL=$NEXT_PUBLIC_AIREC_DASHBOARD_URL \
    NEXT_TELEMETRY_DISABLED=1
RUN npm run build && npm prune --omit=dev

FROM node:22-bookworm-slim
WORKDIR /app
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    AIREC_KEY_FILE=/data/airec-key
COPY --from=build /app ./
# The API key is kept in /data, so that a volume there survives updates
RUN mkdir /data && chown node:node /data
USER node
EXPOSE 4001
CMD ["npm", "start"]
