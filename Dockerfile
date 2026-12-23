FROM node:24-bookworm-slim
WORKDIR /app
COPY package*.json ./
RUN npm ci --omit=dev && mkdir /storage && chown node:node /storage
COPY *.mjs ./
COPY data/ data/
COPY public/ public/
ENV PORT=3000 DB_PATH=/storage/twiggy.db
USER node
EXPOSE 3000
CMD ["node","server.mjs"]
