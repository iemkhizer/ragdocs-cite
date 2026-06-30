# Development-oriented image: runs the Vite dev server for the local demo.
# (A production build would use a multi-stage build served by nginx.)
FROM node:20-slim

WORKDIR /app

COPY package.json ./
# Use package-lock.json if present for reproducible installs; fall back to install.
COPY package-lock.json* ./
RUN npm install

COPY . .

EXPOSE 5173

CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]
