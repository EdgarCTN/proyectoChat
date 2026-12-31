FROM node:24-slim

ENV NEXT_TELEMETRY_DISABLED=1
WORKDIR /app
RUN chown node:node /app
USER node

COPY --chown=node:node package.json package-lock.json ./
RUN npm ci --no-fund --no-audit

COPY --chown=node:node . .
RUN mkdir -p .next

CMD ["npm", "run", "dev", "--", "--hostname", "0.0.0.0"]
