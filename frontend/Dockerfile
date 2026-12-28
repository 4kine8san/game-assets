# --- ビルドステージ: Vite で静的ファイルを生成 ---
FROM node:26-alpine AS build

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .

# 本番では同一オリジン(nginx が /api を backend へプロキシ)で動かすため
# VITE_API_BASE_URL を空にしてビルドする。docker-compose / build 時に上書き可能。
ARG VITE_API_BASE_URL=""
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL
RUN npm run build

# --- 配信ステージ: nginx で静的ファイルを配信 + /api をプロキシ ---
FROM nginx:alpine

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 80