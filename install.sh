#!/bin/bash
set -e

echo "Installing rq..."

# Install dependencies
pip3 install typer httpx rich

# Make wrapper executable
chmod +x rq

# Add to PATH
sudo -H ln -sf "$(pwd)/rq" /usr/local/bin/rq
echo "rq installed to /usr/local/bin/rq"
echo "Run 'rq --help' to get started"
