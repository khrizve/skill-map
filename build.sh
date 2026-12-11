#!/usr/bin/env bash
set -o errexit

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "📦 Installing Python backend dependencies..."
pip install -r "$ROOT_DIR/backend/requirements.txt"

# If running in Render's native Python runtime (where Node/npm isn't preinstalled),
# bootstrap standalone Node.js 22 in user-space without requiring root.
if ! command -v npm >/dev/null 2>&1; then
  echo "⬇️ Bootstrapping Node.js 22 for frontend build..."
  NODE_VERSION="v22.14.0"
  mkdir -p /tmp/node
  curl -fsSL "https://nodejs.org/dist/${NODE_VERSION}/node-${NODE_VERSION}-linux-x64.tar.xz" | tar -xJ -C /tmp/node --strip-components=1
  export PATH="/tmp/node/bin:$PATH"
fi

echo "🏗️ Building React frontend..."
cd "$ROOT_DIR/frontend"
npm ci
npm run build

echo "✅ Unified build complete!"
