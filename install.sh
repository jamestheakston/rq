#!/bin/bash
set -e

echo "Installing rq..."

# Install dependencies
pip3 install typer httpx rich

# Make wrapper executable
chmod +x rq

# Ask if user wants to add to PATH
read -p "Add rq to /usr/local/bin? (requires sudo) [y/N] " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    sudo ln -sf "$(pwd)/rq" /usr/local/bin/rq
    echo "rq installed to /usr/local/bin/rq"
    echo "Run 'rq --help' to get started"
else
    echo "To use rq, run: ./rq or add $(pwd) to your PATH"
fi
