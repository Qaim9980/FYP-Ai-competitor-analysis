#!/usr/bin/env python3
"""
Test script for competitor discovery with enhanced logging.
Run this to verify the logging and discovery system works.
"""

import sys
import importlib.util
from pathlib import Path

def test_discovery():
    print("=" * 60)
    print("COMPETITOR DISCOVERY TEST")
    print("=" * 60)
    print()
    
    # Import CompetitorDiscovery
    discover_path = Path(__file__).parent / "Discover competetor.py"
    if not discover_path.exists():
        print("❌ Error: Discover competetor.py not found")
        return False
    
    spec = importlib.util.spec_from_file_location("discover_competitor", str(discover_path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    CompetitorDiscovery = module.CompetitorDiscovery
    
    # Try to import Ollama executor (optional)
    ollama_executor = None
    ollama_path = Path(__file__).parent / "ollama chat model.py"
    if ollama_path.exists():
        try:
            spec = importlib.util.spec_from_file_location("ollama_chat_model", str(ollama_path))
            ollama_module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(ollama_module)
            OllamaProjectExecutor = ollama_module.OllamaProjectExecutor
            
            print("🤖 Attempting to initialize Ollama executor...")
            try:
                ollama_executor = OllamaProjectExecutor(model="qwen2.5-coder:1.5b")
                print("✅ Ollama executor initialized")
            except Exception as e:
                print(f"⚠️  Ollama not available: {e}")
                print("   Will use heuristic fallback methods")
        except Exception as e:
            print(f"⚠️  Could not load Ollama module: {e}")
    else:
        print("⚠️  Ollama module not found, using heuristic methods")
    
    print()
    print("Initializing CompetitorDiscovery engine...")
    discovery = CompetitorDiscovery(ollama_executor=ollama_executor, timeout=15)
    print("✅ Discovery engine initialized")
    print()
    
    # Test 1: URL-based discovery
    print("-" * 60)
    print("TEST 1: URL-based discovery")
    print("-" * 60)
    test_url = "https://www.shopify.com"
    print(f"Testing with: {test_url}")
    print()
    
    try:
        result = discovery.discover_from_link(
            url=test_url,
            num_competitors=3,
            user_id="test_user"
        )
        
        print()
        print("=" * 60)
        print("RESULTS")
        print("=" * 60)
        print(f"Success: {result.get('success')}")
        print(f"Mode: {result.get('mode')}")
        print(f"Competitors found: {result.get('competitor_count', 0)}")
        print()
        
        if result.get('competitors'):
            print("Competitors:")
            for i, comp in enumerate(result['competitors'], 1):
                print(f"  {i}. {comp.get('name')}")
                print(f"     Website: {comp.get('website')}")
                print(f"     Relevance: {comp.get('relevance')}/100")
                print(f"     Description: {comp.get('description', '')[:80]}...")
                print()
        
        return True
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print()
    print("This test will demonstrate the enhanced logging system.")
    print("Watch for emoji indicators showing each step of the process.")
    print()
    input("Press Enter to start the test...")
    print()
    
    success = test_discovery()
    
    print()
    print("=" * 60)
    if success:
        print("✅ TEST COMPLETED SUCCESSFULLY")
        print()
        print("You should have seen detailed logs with emoji indicators")
        print("showing each step of the discovery process.")
    else:
        print("❌ TEST FAILED")
        print()
        print("Check the error messages above for details.")
    print("=" * 60)
    
    sys.exit(0 if success else 1)
