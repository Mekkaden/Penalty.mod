# WHAT: Lightweight Node.js 20 Alpine image for the Next.js frontend.
FROM node:20-alpine

WORKDIR /app

# WHAT: Install npm packages first (cached unless package.json changes).
COPY package*.json ./
RUN npm ci

# WHAT: Copy frontend code and bake NEXT_PUBLIC_API_URL into the browser bundle.
COPY . .
ARG NEXT_PUBLIC_API_URL=http://localhost:8000
ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL

RUN npm run build

EXPOSE 3000

CMD ["npm", "run", "start"]
