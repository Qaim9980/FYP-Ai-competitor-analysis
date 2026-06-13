"""
Competitor Discovery v2 - Search-Based Approach

Strategy:
1. Use multiple search engines (DuckDuckGo, Bing, Brave) to avoid rate limits
2. Generate varied search queries (competitors, alternatives, "sites like")
3. Collect search results without scraping individual sites
4. Use Ollama in two stages:
   - Stage 1: Analyze each search result individually
   - Stage 2: Aggregate all analyses into final JSON
"""

import requests
import logging
import re
from typing import List, Dict, Any
from datetime import datetime
from urllib.parse import urlparse, quote_plus, parse_qs, unquote
from bs4 import BeautifulSoup
from utils.ollama_json_parser import parse_ollama_json

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class CompetitorDiscoveryV2:
    """Lightweight competitor discovery using search engines + Ollama analysis."""
    
    def __init__(self, ollama_executor=None, timeout: int = 10):
        self.ollama_executor = ollama_executor
        self.timeout = timeout
        self.user_agent = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36"
        }
        self.excluded_domains = {
            "google.com", "bing.com", "duckduckgo.com", "wikipedia.org", "youtube.com",
            "linkedin.com", "facebook.com", "instagram.com", "twitter.com", "x.com",
            "reddit.com", "github.com", "medium.com", "pinterest.com"
        }
    
    def _extract_domain(self, url: str) -> str:
        """Extract clean domain from URL."""
        try:
            host = urlparse(url).netloc.lower()
            return host[4:] if host.startswith("www.") else host
        except:
            return ""
    
    def _is_excluded(self, domain: str) -> bool:
        """Check if domain should be excluded."""
        return any(excl in domain for excl in self.excluded_domains)
    
    def _unwrap_search_link(self, href: str) -> str:
        """Extract actual URL from search engine redirect."""
        if not href:
            return ""
        
        # DuckDuckGo unwrap
        if "duckduckgo.com/l/?" in href:
            query = parse_qs(urlparse(href).query)
            target = query.get("uddg", [""])[0]
            return unquote(target) if target else ""
        
        # Direct URL
        return href
    
    def _generate_queries(self, website: str) -> List[str]:
        """Generate search queries for finding competitors."""
        domain = self._extract_domain(website) if "://" in website else website
        brand = domain.split(".")[0]
        
        return [
            f"{domain} competitors",
            f"{domain} alternatives",
            f"{brand} alternatives",
            f"sites like {brand}",
            f"other platforms like {brand}",
            f"{brand} vs"
        ]
    
    def _search_google(self, query: str) -> List[Dict[str, str]]:
        """Search Google and return results."""
        results = []
        try:
            response = requests.get(
                "https://www.google.com/search",
                params={"q": query, "num": 10},
                headers=self.user_agent,
                timeout=self.timeout
            )
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, "html.parser")
            for item in soup.select("div.g")[:10]:
                link = item.select_one("a")
                if not link:
                    continue
                
                href = link.get("href", "")
                if not href.startswith("http"):
                    continue
                
                domain = self._extract_domain(href)
                if self._is_excluded(domain):
                    continue
                
                title_elem = item.select_one("h3")
                snippet_elem = item.select_one("div.VwiC3b")
                
                results.append({
                    "url": href,
                    "title": title_elem.get_text(strip=True) if title_elem else "",
                    "snippet": snippet_elem.get_text(strip=True) if snippet_elem else "",
                    "domain": domain,
                    "engine": "google"
                })
        except Exception as e:
            logger.warning(f"Google search failed for '{query}': {e}")
        
        return results
    
    def _search_duckduckgo(self, query: str) -> List[Dict[str, str]]:
        """Search DuckDuckGo and return results."""
        results = []
        try:
            response = requests.get(
                "https://duckduckgo.com/html/",
                params={"q": query},
                headers=self.user_agent,
                timeout=self.timeout
            )
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, "html.parser")
            for link in soup.select("a.result__a")[:10]:
                href = self._unwrap_search_link(link.get("href", ""))
                if not href.startswith("http"):
                    continue
                
                domain = self._extract_domain(href)
                if self._is_excluded(domain):
                    continue
                
                results.append({
                    "url": href,
                    "title": link.get_text(strip=True),
                    "snippet": link.find_next("a", class_="result__snippet").get_text(strip=True) if link.find_next("a", class_="result__snippet") else "",
                    "domain": domain,
                    "engine": "duckduckgo"
                })
        except Exception as e:
            logger.warning(f"DuckDuckGo search failed for '{query}': {e}")
        
        return results
    
    def _search_bing(self, query: str) -> List[Dict[str, str]]:
        """Search Bing and return results."""
        results = []
        try:
            response = requests.get(
                "https://www.bing.com/search",
                params={"q": query},
                headers=self.user_agent,
                timeout=self.timeout
            )
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, "html.parser")
            for item in soup.select("li.b_algo")[:10]:
                link = item.select_one("h2 a")
                if not link:
                    continue
                
                href = link.get("href", "")
                if not href.startswith("http"):
                    continue
                
                domain = self._extract_domain(href)
                if self._is_excluded(domain):
                    continue
                
                snippet_elem = item.select_one(".b_caption p")
                results.append({
                    "url": href,
                    "title": link.get_text(strip=True),
                    "snippet": snippet_elem.get_text(strip=True) if snippet_elem else "",
                    "domain": domain,
                    "engine": "bing"
                })
        except Exception as e:
            logger.warning(f"Bing search failed for '{query}': {e}")
        
        return results
    
    def _analyze_result_with_ollama(self, result: Dict[str, str], target_website: str, user_id: str) -> Dict[str, Any]:
        """Analyze single search result with Ollama."""
        if not self.ollama_executor:
            return {
                "is_competitor": False,
                "confidence": 0,
                "reasoning": "Ollama not available"
            }
        
        system_prompt = f"""You are a competitor analysis expert for user {user_id}.
Analyze this search result and determine if it represents a competitor to {target_website}.

Return STRICT JSON:
{{
  "is_competitor": true/false,
  "name": "company/brand name",
  "website": "domain",
  "confidence": 0-100,
  "reasoning": "brief explanation"
}}"""
        
        user_content = f"""Target website: {target_website}

Search result:
Title: {result.get('title', '')}
URL: {result.get('url', '')}
Snippet: {result.get('snippet', '')}
Domain: {result.get('domain', '')}

Is this a competitor?"""
        
        try:
            response = self.ollama_executor._safe_chat(
                system_prompt,
                user_content,
                operation_name="analyze_search_result"
            )
            
            if response.get("success"):
                parsed = parse_ollama_json(response.get("content", ""))
                return {
                    "is_competitor": parsed.get("is_competitor", False),
                    "name": parsed.get("name", result.get("domain", "")),
                    "website": parsed.get("website", result.get("url", "")),
                    "confidence": int(parsed.get("confidence", 0)),
                    "reasoning": parsed.get("reasoning", "")
                }
        except Exception as e:
            logger.warning(f"Ollama analysis failed: {e}")
        
        return {
            "is_competitor": False,
            "confidence": 0,
            "reasoning": "Analysis failed"
        }
    
    def _aggregate_analyses_with_ollama(self, analyses: List[Dict[str, Any]], num_competitors: int, user_id: str) -> List[Dict[str, Any]]:
        """Aggregate individual analyses into final competitor list."""
        if not self.ollama_executor:
            # Fallback: simple filtering
            competitors = [a for a in analyses if a.get("is_competitor")]
            return sorted(competitors, key=lambda x: x.get("confidence", 0), reverse=True)[:num_competitors]
        
        system_prompt = f"""You are a competitor analysis expert for user {user_id}.
Review these individual competitor analyses and create a final deduplicated list of the top {num_competitors} competitors.

Return STRICT JSON:
{{
  "competitors": [
    {{
      "name": "company name",
      "website": "https://domain.com",
      "description": "brief description",
      "confidence": 0-100
    }}
  ]
}}

Rules:
- Deduplicate (same company with different URLs = one entry)
- Rank by confidence
- Return exactly {num_competitors} competitors (or fewer if not enough found)
- Only include actual competitors, not generic sites"""
        
        analyses_text = "\n\n".join([
            f"Analysis {i+1}:\n{a}"
            for i, a in enumerate(analyses) if a.get("is_competitor")
        ])
        
        user_content = f"""Individual analyses:
{analyses_text}

Create final competitor list (top {num_competitors})."""
        
        try:
            response = self.ollama_executor._safe_chat(
                system_prompt,
                user_content,
                operation_name="aggregate_competitors"
            )
            
            if response.get("success"):
                parsed = parse_ollama_json(response.get("content", ""))
                return parsed.get("competitors", [])[:num_competitors]
        except Exception as e:
            logger.warning(f"Ollama aggregation failed: {e}")
        
        # Fallback
        competitors = [a for a in analyses if a.get("is_competitor")]
        return sorted(competitors, key=lambda x: x.get("confidence", 0), reverse=True)[:num_competitors]
    
    def discover(self, website: str, num_competitors: int = 5, user_id: str = "system") -> Dict[str, Any]:
        """
        Discover competitors using search-based approach.
        
        Args:
            website: Target website (e.g., "daraz.pk")
            num_competitors: Number of competitors to find (1-10)
            user_id: User ID for tracking
        
        Returns:
            {
                "success": bool,
                "website": str,
                "competitors": [list of competitors],
                "count": int,
                "timestamp": str
            }
        """
        logger.info(f"🚀 Starting competitor discovery for: {website}")
        logger.info(f"🎯 Target: {num_competitors} competitors")
        
        num_competitors = max(1, min(10, num_competitors))
        
        # Generate queries
        logger.info("🔎 Generating search queries...")
        queries = self._generate_queries(website)
        logger.info(f"📝 Generated {len(queries)} queries")
        
        # Collect search results
        logger.info("🌍 Searching multiple engines...")
        all_results = []
        
        for query in queries:
            logger.info(f"  🔍 Query: {query}")
            
            # Try Google first
            google_results = self._search_google(query)
            all_results.extend(google_results)
            
            # Try Bing as backup
            bing_results = []
            if len(google_results) < 5:
                bing_results = self._search_bing(query)
                all_results.extend(bing_results)
            
            # Stop if we have enough results
            if len(all_results) >= 30:
                break
        
        logger.info(f"📊 Collected {len(all_results)} search results")
        
        # Deduplicate by domain
        seen_domains = set()
        unique_results = []
        for result in all_results:
            domain = result.get("domain", "")
            if domain and domain not in seen_domains:
                seen_domains.add(domain)
                unique_results.append(result)
        
        logger.info(f"📋 {len(unique_results)} unique domains")
        
        # Stage 1: Analyze each result
        logger.info("🤖 Stage 1: Analyzing each result with Ollama...")
        analyses = []
        for i, result in enumerate(unique_results[:30], 1):  # Limit to 30 for performance
            logger.info(f"  [{i}/{min(30, len(unique_results))}] Analyzing: {result.get('domain', '')}")
            analysis = self._analyze_result_with_ollama(result, website, user_id)
            if analysis.get("is_competitor"):
                analyses.append(analysis)
                logger.info(f"    ✅ Competitor (confidence: {analysis.get('confidence', 0)})")
            else:
                logger.info(f"    ⚠️  Not a competitor")
        
        logger.info(f"✅ Stage 1 complete: {len(analyses)} potential competitors")
        
        # Stage 2: Aggregate
        logger.info("🤖 Stage 2: Aggregating results...")
        final_competitors = self._aggregate_analyses_with_ollama(analyses, num_competitors, user_id)
        
        logger.info(f"✅ Discovery complete: {len(final_competitors)} competitors found")
        
        return {
            "success": True,
            "website": website,
            "competitors": final_competitors,
            "count": len(final_competitors),
            "metadata": {
                "queries_used": len(queries),
                "results_collected": len(all_results),
                "unique_domains": len(unique_results),
                "stage1_candidates": len(analyses)
            },
            "timestamp": datetime.now().isoformat()
        }


# Example usage
if __name__ == "__main__":
    import importlib.util
    from pathlib import Path
    
    # Import OllamaProjectExecutor
    spec = importlib.util.spec_from_file_location(
        "ollama_chat_model",
        Path(__file__).parent / "ollama chat model.py"
    )
    ollama_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ollama_module)
    OllamaProjectExecutor = ollama_module.OllamaProjectExecutor
    
    executor = OllamaProjectExecutor(model="phi:latest")
    discovery = CompetitorDiscoveryV2(ollama_executor=executor)
    
    result = discovery.discover(
        website="daraz.pk",
        num_competitors=5,
        user_id="test_user"
    )
    
    print("\n" + "="*60)
    print("COMPETITOR DISCOVERY RESULT")
    print("="*60)
    print(f"Website: {result['website']}")
    print(f"Competitors Found: {result['count']}")
    
    if result['competitors']:
        print("\nCompetitors:")
        for i, comp in enumerate(result['competitors'], 1):
            print(f"  {i}. {comp.get('name', 'N/A')}")
            print(f"     Website: {comp.get('website', 'N/A')}")
            print(f"     Confidence: {comp.get('confidence', 0)}/100")
            print(f"     Description: {comp.get('description', 'N/A')}")
