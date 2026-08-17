#!/bin/bash
# Quick-start script: starts Qdrant and the API server locally.
set -e

echo "Starting Qdrant via Docker..."
docker compose up qdrant -d

echo "Waiting for Qdrant to be healthy..."
until curl -sf http://localhost:6333/healthz > /dev/null 2>&1; do
    sleep 1
done
echo "Qdrant is ready."

echo "Starting API server..."
python main.py
