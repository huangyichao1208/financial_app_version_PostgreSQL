#!/usr/bin/env bash

set -euo pipefail

APP_DIR="/home/yichaohuang/apps/financial-app"
UV="/home/yichaohuang/.local/bin/uv"
SERVICE="financial-app"
HEALTH_URL="http://127.0.0.1:8000/"

# Read the commit SHA sent by GitHub Actions
COMMIT_SHA="${SSH_ORIGINAL_COMMAND:-}"

# Validate the commit SHA
if [[ ! "$COMMIT_SHA" =~ ^[0-9a-f]{40}$ ]]; then
    echo "Invalid commit SHA"
    exit 1
fi

# Enter the project directory
cd "$APP_DIR"

# Fetch the latest main branch
echo "Fetching latest code..."
git fetch origin main

# Only deploy the current main branch commit
if [[ "$(git rev-parse FETCH_HEAD)" != "$COMMIT_SHA" ]]; then
    echo "Commit does not match the latest main branch"
    exit 1
fi

# Update the application
echo "Updating application..."
git switch main
git merge --ff-only "$COMMIT_SHA"

# Verify the deployed version
if [[ "$(git rev-parse HEAD)" != "$COMMIT_SHA" ]]; then
    echo "Unexpected local commit"
    exit 1
fi

# Install dependencies
echo "Installing dependencies..."
"$UV" sync --locked

# Restart the application
echo "Restarting application..."
sudo -n /usr/bin/systemctl restart "$SERVICE"

# Check application health
echo "Checking application health..."

for i in {1..15}; do
    if curl -fsS --max-time 5 "$HEALTH_URL" > /dev/null; then
        echo "Deployed $COMMIT_SHA successfully"
        exit 0
    fi

    sleep 2
done

echo "Deployment failed: application health check failed"
exit 1