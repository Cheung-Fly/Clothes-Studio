# syntax=docker/dockerfile:1

FROM node:22-alpine AS build

WORKDIR /repo
COPY package.json package-lock.json ./
COPY apps/student/package.json apps/student/package.json
COPY apps/admin/package.json apps/admin/package.json
RUN npm ci

COPY apps ./apps
RUN npm run build:student
RUN ADMIN_BASE=/admin/ npm run build:admin

FROM nginx:1.27-alpine

COPY deploy/web/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /repo/apps/student/dist /usr/share/nginx/html/student
COPY --from=build /repo/apps/admin/dist /usr/share/nginx/html/admin

EXPOSE 80
HEALTHCHECK --interval=30s --timeout=3s --retries=3 \
  CMD wget -q -O /dev/null http://127.0.0.1/healthz || exit 1
