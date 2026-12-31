FROM node:22-slim
WORKDIR /opt/deps
COPY package.json package-lock.json ./
RUN npm ci --ignore-scripts --no-audit --no-fund && npm rebuild esbuild 2>/dev/null || true
# Resolution from /work walks up to /node_modules: no symlink needed inside the workspace.
RUN ln -s /opt/deps/node_modules /node_modules
ENV PATH=/opt/deps/node_modules/.bin:$PATH
