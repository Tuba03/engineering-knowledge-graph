#!/bin/bash

# Engineering Knowledge Graph Startup Script

echo "=========================================="
echo "Engineering Knowledge Graph"
echo "=========================================="
echo ""

# Check if .env file exists
if [ ! -f .env ]; then
    echo "⚠️  .env file not found!"
    echo "Creating .env from .env.example..."
    if [ -f .env.example ]; then
        cp .env.example .env
        echo "✅ Created .env file. Please add your OPENAI_API_KEY!"
    else
        echo "OPENAI_API_KEY=your-key-here" > .env
        echo "✅ Created .env file. Please add your OPENAI_API_KEY!"
    fi
    echo ""
fi

# Check if Docker is running
if ! docker info > /dev/null 2>&1; then
    echo "❌ Docker is not running. Please start Docker and try again."
    exit 1
fi

echo "Starting services with docker-compose..."
echo ""

docker-compose up --build

