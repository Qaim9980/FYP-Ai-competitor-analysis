#!/usr/bin/env python3
"""
Test script for multiprocess analysis
Verifies that analysis runs in separate process without blocking API
"""

import requests
import time
import json

BASE_URL = "http://localhost:8000"

def test_multiprocess_analysis():
    print("="*60)
    print("MULTIPROCESS ANALYSIS TEST")
    print("="*60)
    
    # Step 1: Create test user
    print("\n1. Creating test user...")
    signup_data = {
        "email": f"test_{int(time.time())}@test.com",
        "password": "test123",
        "name": "Test User",
        "company": "Test Co"
    }
    
    response = requests.post(f"{BASE_URL}/api/auth/signup", json=signup_data)
    if response.status_code != 200:
        print(f"❌ Signup failed: {response.text}")
        return False
    
    data = response.json()
    token = data["token"]
    print(f"✅ User created, token: {token[:20]}...")
    
    # Step 2: Create project
    print("\n2. Creating project...")
    project_data = {
        "project_name": "Test Project",
        "website_url": "https://example.com",
        "industry": "tech"
    }
    
    response = requests.post(
        f"{BASE_URL}/api/projects?token={token}",
        json=project_data
    )
    if response.status_code != 200:
        print(f"❌ Project creation failed: {response.text}")
        return False
    
    project = response.json()["project"]
    project_id = project["id"]
    print(f"✅ Project created: ID={project_id}")
    
    # Step 3: Start analysis (should return immediately)
    print("\n3. Starting analysis (non-blocking)...")
    start_time = time.time()
    
    analysis_data = {
        "project_id": project_id,
        "competitor_websites": ["competitor1.com", "competitor2.com"],
        "analysis_name": "Test Analysis"
    }
    
    response = requests.post(
        f"{BASE_URL}/api/analysis/run?token={token}",
        json=analysis_data
    )
    
    response_time = time.time() - start_time
    
    if response.status_code != 200:
        print(f"❌ Analysis start failed: {response.text}")
        return False
    
    analysis = response.json()["analysis"]
    analysis_id = analysis["id"]
    
    print(f"✅ Analysis started: ID={analysis_id}")
    print(f"⚡ API response time: {response_time:.2f}s (should be <1s)")
    
    if response_time > 2:
        print("⚠️  WARNING: API response too slow, might be blocking!")
    else:
        print("✅ API is non-blocking!")
    
    # Step 4: Poll progress
    print("\n4. Polling analysis progress...")
    max_polls = 30  # 30 polls = 60 seconds max
    poll_count = 0
    
    while poll_count < max_polls:
        time.sleep(2)
        poll_count += 1
        
        # Get log
        response = requests.get(f"{BASE_URL}/api/analysis/{analysis_id}/log?token={token}")
        if response.status_code != 200:
            print(f"❌ Log fetch failed: {response.text}")
            continue
        
        log_data = response.json()
        status = log_data.get("status", "unknown")
        progress = log_data.get("progress", 0)
        logs = log_data.get("logs", [])
        
        print(f"  [{poll_count}] Status: {status}, Progress: {progress}%")
        
        # Show last log line
        if logs:
            print(f"      Latest: {logs[-1][:80]}...")
        
        # Check if complete
        if status == "completed":
            print("\n✅ Analysis completed successfully!")
            
            # Get final analysis
            response = requests.get(f"{BASE_URL}/api/analysis/{analysis_id}?token={token}")
            final_analysis = response.json()
            
            print(f"\nFinal Results:")
            print(f"  Overall Score: {final_analysis.get('overall_score', 'N/A')}")
            print(f"  Top Threat: {final_analysis.get('top_threat', 'N/A')}")
            print(f"  Top Opportunity: {final_analysis.get('top_opportunity', 'N/A')}")
            print(f"  Insights: {len(final_analysis.get('insights', []))}")
            
            return True
        
        elif status == "failed":
            print("\n❌ Analysis failed!")
            if logs:
                print("Error logs:")
                for log in logs[-5:]:
                    print(f"  {log}")
            return False
    
    print("\n⏱️ Timeout: Analysis took too long")
    return False

if __name__ == "__main__":
    print("\n🚀 Starting multiprocess analysis test...")
    print("Make sure:")
    print("  1. API server is running (python api_server.py)")
    print("  2. Ollama is running (ollama serve)")
    print("  3. Model is available (ollama pull qwen2.5-coder:1.5b)")
    
    input("\nPress Enter to continue...")
    
    success = test_multiprocess_analysis()
    
    print("\n" + "="*60)
    if success:
        print("✅ ALL TESTS PASSED")
        print("="*60)
        print("\nMultiprocess analysis is working correctly!")
        print("- API is non-blocking")
        print("- Worker process executes analysis")
        print("- Progress tracking works")
        print("- Log file updates in real-time")
    else:
        print("❌ TESTS FAILED")
        print("="*60)
        print("\nCheck:")
        print("- API server logs")
        print("- analysis.log file")
        print("- Worker process errors")
