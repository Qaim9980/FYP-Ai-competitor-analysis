#!/bin/bash

# Quick test script for multiprocess analysis
# Tests that API is non-blocking and worker process runs correctly

echo "=========================================="
echo "MULTIPROCESS ANALYSIS - QUICK TEST"
echo "=========================================="
echo ""

# Check if API is running
echo "1. Checking if API is running..."
if curl -s http://localhost:8000/health > /dev/null 2>&1; then
    echo "✅ API is running"
else
    echo "❌ API is not running!"
    echo "   Start it with: python api_server.py"
    exit 1
fi

# Check if Ollama is running
echo ""
echo "2. Checking if Ollama is running..."
if curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
    echo "✅ Ollama is running"
else
    echo "⚠️  Ollama is not running (analysis will use fallback)"
    echo "   Start it with: ollama serve"
fi

# Create test user
echo ""
echo "3. Creating test user..."
TIMESTAMP=$(date +%s)
EMAIL="test_${TIMESTAMP}@test.com"

SIGNUP_RESPONSE=$(curl -s -X POST http://localhost:8000/api/auth/signup \
  -H "Content-Type: application/json" \
  -d "{\"email\":\"$EMAIL\",\"password\":\"test123\",\"name\":\"Test User\",\"company\":\"Test Co\"}")

TOKEN=$(echo $SIGNUP_RESPONSE | grep -o '"token":"[^"]*' | cut -d'"' -f4)

if [ -z "$TOKEN" ]; then
    echo "❌ Failed to create user"
    echo "Response: $SIGNUP_RESPONSE"
    exit 1
fi

echo "✅ User created: $EMAIL"
echo "   Token: ${TOKEN:0:20}..."

# Create project
echo ""
echo "4. Creating project..."
PROJECT_RESPONSE=$(curl -s -X POST "http://localhost:8000/api/projects?token=$TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"project_name":"Test Project","website_url":"https://example.com","industry":"tech"}')

PROJECT_ID=$(echo $PROJECT_RESPONSE | grep -o '"id":[0-9]*' | head -1 | cut -d':' -f2)

if [ -z "$PROJECT_ID" ]; then
    echo "❌ Failed to create project"
    echo "Response: $PROJECT_RESPONSE"
    exit 1
fi

echo "✅ Project created: ID=$PROJECT_ID"

# Start analysis and measure response time
echo ""
echo "5. Starting analysis (measuring response time)..."
echo "   This should return IMMEDIATELY (<1 second)"
echo ""

START_TIME=$(date +%s.%N)

ANALYSIS_RESPONSE=$(curl -s -X POST "http://localhost:8000/api/analysis/run?token=$TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"project_id\":$PROJECT_ID,\"competitor_websites\":[\"competitor1.com\",\"competitor2.com\"],\"analysis_name\":\"Test Analysis\"}")

END_TIME=$(date +%s.%N)
RESPONSE_TIME=$(echo "$END_TIME - $START_TIME" | bc)

ANALYSIS_ID=$(echo $ANALYSIS_RESPONSE | grep -o '"id":[0-9]*' | head -1 | cut -d':' -f2)

if [ -z "$ANALYSIS_ID" ]; then
    echo "❌ Failed to start analysis"
    echo "Response: $ANALYSIS_RESPONSE"
    exit 1
fi

echo "✅ Analysis started: ID=$ANALYSIS_ID"
echo "⚡ Response time: ${RESPONSE_TIME}s"

if (( $(echo "$RESPONSE_TIME > 2" | bc -l) )); then
    echo "⚠️  WARNING: Response time > 2s, API might be blocking!"
else
    echo "✅ API is non-blocking!"
fi

# Poll progress
echo ""
echo "6. Polling analysis progress (max 30 seconds)..."
echo "   Press Ctrl+C to stop"
echo ""

for i in {1..15}; do
    sleep 2
    
    LOG_RESPONSE=$(curl -s "http://localhost:8000/api/analysis/$ANALYSIS_ID/log?token=$TOKEN")
    
    STATUS=$(echo $LOG_RESPONSE | grep -o '"status":"[^"]*' | cut -d'"' -f4)
    PROGRESS=$(echo $LOG_RESPONSE | grep -o '"progress":[0-9]*' | cut -d':' -f2)
    
    echo "  [$i] Status: $STATUS, Progress: $PROGRESS%"
    
    if [ "$STATUS" = "completed" ]; then
        echo ""
        echo "✅ Analysis completed successfully!"
        
        # Get final results
        FINAL_RESPONSE=$(curl -s "http://localhost:8000/api/analysis/$ANALYSIS_ID?token=$TOKEN")
        SCORE=$(echo $FINAL_RESPONSE | grep -o '"overall_score":[0-9.]*' | cut -d':' -f2)
        
        echo ""
        echo "Final Results:"
        echo "  Overall Score: $SCORE"
        echo ""
        echo "=========================================="
        echo "✅ ALL TESTS PASSED"
        echo "=========================================="
        echo ""
        echo "Multiprocess analysis is working!"
        echo "- API responded in ${RESPONSE_TIME}s (non-blocking)"
        echo "- Worker process completed analysis"
        echo "- Progress tracking works"
        echo ""
        echo "Check analysis.log for detailed logs:"
        echo "  tail -f analysis.log"
        exit 0
    fi
    
    if [ "$STATUS" = "failed" ]; then
        echo ""
        echo "❌ Analysis failed!"
        echo ""
        echo "Check logs:"
        echo "  tail -20 analysis.log"
        exit 1
    fi
done

echo ""
echo "⏱️  Timeout: Analysis took too long (>30s)"
echo ""
echo "Check if worker process is running:"
echo "  ps aux | grep analysis_worker"
echo ""
echo "Check logs:"
echo "  tail -f analysis.log"
exit 1
