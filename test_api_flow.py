#!/usr/bin/env python3
"""Test the complete API flow"""

import requests
import json
import time

API_URL = "http://localhost:8000"

def test_signup():
    """Test signup"""
    print("\n=== Testing Signup ===")
    data = {
        "email": f"user{int(time.time())}@test.com",
        "password": "testpass123",
        "name": "Test User",
        "company": "Test Company"
    }
    
    resp = requests.post(f"{API_URL}/api/auth/signup", json=data)
    print(f"Status: {resp.status_code}")
    result = resp.json()
    print(f"Response: {json.dumps(result, indent=2)}")
    
    return result.get("token"), result.get("user", {})

def test_get_profile(token):
    """Test get profile"""
    print("\n=== Testing Get Profile ===")
    resp = requests.get(f"{API_URL}/api/profile?token={token}")
    print(f"Status: {resp.status_code}")
    result = resp.json()
    print(f"Response: {json.dumps(result, indent=2)}")
    return result

def test_onboarding(token):
    """Test onboarding"""
    print("\n=== Testing Onboarding ===")
    data = {
        "business_type": "SaaS",
        "industry": "Technology",
        "website_url": "https://mycompany.com",
        "main_goal": "Increase market share",
        "competitors": ["https://competitor1.com", "https://competitor2.com"],
        "company_size": "10-50",
        "budget": "$10,000-$50,000"
    }
    
    resp = requests.post(f"{API_URL}/api/onboarding/submit?token={token}", json=data)
    print(f"Status: {resp.status_code}")
    result = resp.json()
    print(f"Response: {json.dumps(result, indent=2)}")
    return result

def test_create_project(token):
    """Test create project"""
    print("\n=== Testing Create Project ===")
    data = {
        "project_name": "My First Project",
        "website_url": "https://mycompany.com",
        "description": "Our main business",
        "industry": "Technology"
    }
    
    resp = requests.post(f"{API_URL}/api/projects?token={token}", json=data)
    print(f"Status: {resp.status_code}")
    result = resp.json()
    print(f"Response: {json.dumps(result, indent=2)}")
    
    return result.get("project", {}).get("id")

def test_get_projects(token):
    """Test get projects"""
    print("\n=== Testing Get Projects ===")
    resp = requests.get(f"{API_URL}/api/projects?token={token}")
    print(f"Status: {resp.status_code}")
    result = resp.json()
    print(f"Response: {json.dumps(result, indent=2)}")
    return result

def test_run_analysis(token, project_id):
    """Test run analysis"""
    print("\n=== Testing Run Analysis ===")
    data = {
        "project_id": project_id,
        "analysis_name": "Competitive Analysis",
        "competitor_websites": ["https://competitor1.com", "https://competitor2.com"]
    }
    
    resp = requests.post(f"{API_URL}/api/analysis/run?token={token}", json=data)
    print(f"Status: {resp.status_code}")
    result = resp.json()
    print(f"Response: {json.dumps(result, indent=2)}")
    
    return result.get("analysis", {}).get("id")

def test_get_analyses(token):
    """Test get analyses"""
    print("\n=== Testing Get Analyses ===")
    resp = requests.get(f"{API_URL}/api/analysis?token={token}")
    print(f"Status: {resp.status_code}")
    result = resp.json()
    print(f"Response: {json.dumps(result, indent=2)}")
    return result

def test_get_dashboard_stats(token):
    """Test get dashboard stats"""
    print("\n=== Testing Get Dashboard Stats ===")
    resp = requests.get(f"{API_URL}/api/dashboard/stats?token={token}")
    print(f"Status: {resp.status_code}")
    result = resp.json()
    print(f"Response: {json.dumps(result, indent=2)}")
    return result

def main():
    """Run all tests"""
    print("Testing API Flow...")
    
    # Signup
    token, user = test_signup()
    if not token:
        print("❌ Signup failed!")
        return
    print(f"✅ Signup successful! Token: {token[:20]}...")
    
    # Get profile
    test_get_profile(token)
    
    # Onboarding
    test_onboarding(token)
    
    # Create project
    project_id = test_create_project(token)
    if not project_id:
        print("❌ Create project failed!")
        return
    print(f"✅ Project created! ID: {project_id}")
    
    # Get projects
    test_get_projects(token)
    
    # Run analysis
    analysis_id = test_run_analysis(token, project_id)
    if not analysis_id:
        print("❌ Run analysis failed!")
        return
    print(f"✅ Analysis created! ID: {analysis_id}")
    
    # Get analyses
    test_get_analyses(token)
    
    # Dashboard stats
    test_get_dashboard_stats(token)
    
    print("\n✅ All tests completed!")

if __name__ == "__main__":
    main()
