#!/bin/bash

# Competitive Intelligence Platform - Optimized Startup Script

echo "🚀 Starting Competitive Intelligence Platform (Optimized)"
echo "=================================================="

# Check if Python is installed
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 is not installed. Please install Python 3.8 or higher."
    exit 1
fi

# Check if Node.js is installed
if ! command -v node &> /dev/null; then
    echo "❌ Node.js is not installed. Please install Node.js 16 or higher."
    exit 1
fi

# Install Python dependencies
echo "📦 Installing Python dependencies..."
pip install -r requirements-api.txt

# Initialize databases
echo "🗄️  Initializing databases..."
python3 init_users_db.py

# Start backend with optimized settings
echo "🔧 Starting optimized backend server..."
echo "   - Workers: 4"
echo "   - Caching: Enabled"
echo "   - Compression: Enabled"
echo "   - Async: Enabled"
echo ""

# Run backend in background
uvicorn api_server:app --host 0.0.0.0 --port 8000 --workers 4 &
BACKEND_PID=$!

echo "✅ Backend started (PID: $BACKEND_PID)"
echo "   URL: http://localhost:8000"
echo "   Docs: http://localhost:8000/docs"
echo ""

# Wait for backend to be ready
echo "⏳ Waiting for backend to be ready..."
sleep 3

# Check if backend is running
if curl -s http://localhost:8000/health > /dev/null; then
    echo "✅ Backend is healthy"
else
    echo "❌ Backend failed to start"
    kill $BACKEND_PID
    exit 1
fi

# Start frontend
echo ""
echo "🎨 Starting frontend..."
cd frontend-new

# Install frontend dependencies if needed
if [ ! -d "node_modules" ]; then
    echo "📦 Installing frontend dependencies..."
    npm install
fi

# Start frontend dev server
echo "🚀 Starting frontend dev server..."
npm run dev &
FRONTEND_PID=$!

echo ""
echo "=================================================="
echo "✅ Platform is running!"
echo "=================================================="
echo ""
echo "📊 Backend:  http://localhost:8000"
echo "🎨 Frontend: http://localhost:5173"
echo "📚 API Docs: http://localhost:8000/docs"
echo ""
echo "Performance Features:"
echo "  ✓ Response caching (30s TTL)"
echo "  ✓ GZip compression"
echo "  ✓ Async processing"
echo "  ✓ Request retry & timeout"
echo "  ✓ Connection pooling"
echo ""
echo "Press Ctrl+C to stop all services"
echo ""

# Trap Ctrl+C to cleanup
trap "echo ''; echo '🛑 Stopping services...'; kill $BACKEND_PID $FRONTEND_PID; exit 0" INT

# Wait for processes
wait
