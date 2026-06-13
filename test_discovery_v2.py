"""
Test script for Competitor Discovery V2
"""

import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent))

from Discover_competitor_v2 import CompetitorDiscoveryV2
import importlib.util

def load_ollama():
    """Load Ollama executor"""
    spec = importlib.util.spec_from_file_location(
        "ollama_chat_model",
        Path(__file__).parent / "ollama chat model.py"
    )
    ollama_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ollama_module)
    return ollama_module.OllamaProjectExecutor

def test_discovery():
    """Test competitor discovery"""
    print("="*70)
    print("COMPETITOR DISCOVERY V2 TEST")
    print("="*70)
    
    # Load Ollama
    print("\n📦 Loading Ollama executor...")
    try:
        OllamaProjectExecutor = load_ollama()
        executor = OllamaProjectExecutor(model="phi:latest")
        print("✅ Ollama loaded successfully")
    except Exception as e:
        print(f"❌ Failed to load Ollama: {e}")
        return
    
    # Initialize discovery
    print("\n🔧 Initializing discovery engine...")
    discovery = CompetitorDiscoveryV2(ollama_executor=executor)
    print("✅ Discovery engine initialized")
    
    # Test cases
    test_cases = [
        ("daraz.pk", 5),
        ("amazon.com", 3),
    ]
    
    for website, num_competitors in test_cases:
        print("\n" + "="*70)
        print(f"TEST: {website} (finding {num_competitors} competitors)")
        print("="*70)
        
        try:
            result = discovery.discover(
                website=website,
                num_competitors=num_competitors,
                user_id="test_user"
            )
            
            print(f"\n✅ Success: {result.get('success')}")
            print(f"📊 Competitors found: {result.get('count')}")
            
            if result.get('competitors'):
                print("\n🏆 COMPETITORS:")
                for i, comp in enumerate(result['competitors'], 1):
                    print(f"\n  {i}. {comp.get('name', 'N/A')}")
                    print(f"     Website: {comp.get('website', 'N/A')}")
                    print(f"     Confidence: {comp.get('confidence', 0)}/100")
                    desc = comp.get('description', 'N/A')
                    if len(desc) > 100:
                        desc = desc[:100] + "..."
                    print(f"     Description: {desc}")
            
            print(f"\n📈 Metadata:")
            metadata = result.get('metadata', {})
            print(f"  - Queries used: {metadata.get('queries_used', 0)}")
            print(f"  - Results collected: {metadata.get('results_collected', 0)}")
            print(f"  - Unique domains: {metadata.get('unique_domains', 0)}")
            print(f"  - Stage 1 candidates: {metadata.get('stage1_candidates', 0)}")
            
        except Exception as e:
            print(f"\n❌ Error: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    test_discovery()
