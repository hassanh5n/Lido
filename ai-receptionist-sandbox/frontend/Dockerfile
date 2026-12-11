FROM node:22-alpine

WORKDIR /app

ARG VITE_CTA_BOOKING_URL=#
ENV VITE_CTA_BOOKING_URL=$VITE_CTA_BOOKING_URL

COPY package*.json ./
RUN npm install --no-audit --no-fund

COPY . .
RUN npm run build
