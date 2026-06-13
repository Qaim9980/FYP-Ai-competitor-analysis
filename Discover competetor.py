"""
Competitor Discovery from User-Provided Links

Implemented discovery modes:
1. Website-seed mode:
   - Start from the project/analyzed website URL.
   - Scrape enough context (title/text) to understand the business.
   - Search for competitor candidates and verify relevance by light scraping.

2. Topic/article mode (e.g., "alternatives-to-daraz-in-pakistan"):
   - Treat input as a search topic instead of URL.
   - Search and scrape ranking/listicle/comparison articles.
   - Extract outbound domains from those articles as competitor candidates.
   - Verify candidate relevance and keep top N competitors.

Output expectation:
- Return cleaned, verified competitor websites.
- Provide CSV/newline-ready competitor list for analysis input.
"""

import requests
from bs4 import BeautifulSoup
import logging
import json
import re
import base64
from typing import Optional, Dict, Any, List
from datetime import datetime
from urllib.parse import urlparse, parse_qs, unquote, urljoin, quote_plus
from xml.etree import ElementTree as ET
from utils.ollama_json_parser import parse_ollama_json

try:
    from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError
    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    sync_playwright = None
    PlaywrightTimeoutError = Exception
    PLAYWRIGHT_AVAILABLE = False

logging.basicConfig(
    level=logging.INFO,
    format='{"timestamp": "%(asctime)s", "level": "%(levelname)s", "module": "%(name)s", "message": "%(message)s"}'
)
logger = logging.getLogger(__name__)


class CompetitorDiscovery:
    """Discovers competitors from seed URLs using scraping, relevance checks, and extraction."""
    
    def __init__(self, ollama_executor=None, timeout: int = 30):
        """
        Initialize competitor discovery.
        
        Args:
            ollama_executor: OllamaProjectExecutor instance for analysis
            timeout: Request timeout in seconds
        """
        self.ollama_executor = ollama_executor
        self.timeout = timeout
        self.user_agent = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
        self.search_url = "https://duckduckgo.com/html/"
        self.search_url_bing = "https://www.bing.com/search"
        self.bing_copilot_url = "https://www.bing.com/search"
        self.google_search_url = "https://www.google.com/search"
        self.stop_words = {
            "the", "and", "for", "with", "that", "this", "from", "your", "you", "are", "our",
            "their", "have", "has", "was", "were", "will", "can", "all", "any", "how", "what",
            "when", "where", "which", "about", "into", "than", "then", "them", "they", "its",
            "platform", "software", "solution", "service", "company", "home", "page", "learn",
            "more", "contact", "pricing", "features", "products", "alternative", "alternatives",
            "competitor", "competitors", "comparison", "compare", "best", "top", "site", "sites",
            "like", "online", "shopping", "marketplace"
        }
        self.excluded_domains = {
            "google.com", "bing.com", "duckduckgo.com", "wikipedia.org", "youtube.com",
            "linkedin.com", "facebook.com", "instagram.com", "x.com", "twitter.com",
            "reddit.com", "github.com", "medium.com", "pinterest.com", "threads.net",
            "flipboard.com", "bsky.app", "tiktok.com", "whatsapp.com", "telegram.me",
            "dictionary.com", "cambridge.org", "merriam-webster.com", "wiktionary.org",
            "apple.com", "play.google.com", "googleapis.com"
        }

    def _extract_domains_from_links(self, links: List[str]) -> List[str]:
        domains: List[str] = []
        seen = set()
        for link in links:
            domain = self._extract_domain(link)
            if not domain or domain in seen:
                continue
            seen.add(domain)
            domains.append(domain)
        return domains

    def _scrape_assistant_results_headless(self, query: str, engine: str) -> Dict[str, Any]:
        """
        Scrape rendered search assistant sections (Bing Copilot / Google AI-like answer areas)
        with a real headless browser and capture visible answer text plus cited links.
        """
        if not PLAYWRIGHT_AVAILABLE:
            return {
                "success": False,
                "engine": engine,
                "query": query,
                "error": "Playwright is not installed. Install with: pip install playwright && python -m playwright install chromium",
                "timestamp": datetime.now().isoformat(),
            }

        if engine == "bing":
            target_url = f"{self.bing_copilot_url}?q={quote_plus(query)}&showconv=1"
            text_selectors = ["#b_sydConvCont", ".b_ans", "#b_results", "main"]
            link_selector = "#b_sydConvCont a[href], .b_ans a[href], #b_results a[href]"
        elif engine == "google":
            target_url = f"{self.google_search_url}?q={quote_plus(query)}"
            text_selectors = ["[data-sokoban-container]", "#search", "main"]
            link_selector = "#search a[href], main a[href]"
        else:
            return {
                "success": False,
                "engine": engine,
                "query": query,
                "error": f"Unsupported engine: {engine}",
                "timestamp": datetime.now().isoformat(),
            }

        logger.info(f"🤖 Headless scrape ({engine}) for query: {query}")
        browser = None
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True)
                context = browser.new_context(
                    user_agent=self.user_agent["User-Agent"],
                    viewport={"width": 1366, "height": 768},
                )
                page = context.new_page()
                page.goto(target_url, timeout=self.timeout * 1000, wait_until="domcontentloaded")
                page.wait_for_timeout(2500)

                extracted_blocks: List[str] = []
                for selector in text_selectors:
                    try:
                        nodes = page.locator(selector).all()
                        for node in nodes[:5]:
                            block = (node.inner_text(timeout=2000) or "").strip()
                            if block and len(block) > 80:
                                extracted_blocks.append(block)
                    except PlaywrightTimeoutError:
                        continue
                    except Exception as e:
                        logger.warning(f"Headless text extraction failed for selector {selector}: {e}")

                links: List[str] = []
                seen_links = set()
                try:
                    href_nodes = page.locator(link_selector).all()
                except Exception:
                    href_nodes = page.locator("a[href]").all()

                for anchor in href_nodes[:180]:
                    try:
                        href = (anchor.get_attribute("href") or "").strip()
                    except Exception:
                        continue
                    if not href:
                        continue
                    normalized = self._unwrap_search_link(href)
                    if not normalized.startswith(("http://", "https://")):
                        continue
                    if self._is_low_value_url(normalized):
                        continue
                    domain = self._extract_domain(normalized)
                    if self._is_excluded_candidate(domain, ""):
                        continue
                    if normalized in seen_links:
                        continue
                    seen_links.add(normalized)
                    links.append(normalized)
                    if len(links) >= 120:
                        break

                context.close()

            text_blob = "\n\n".join(extracted_blocks)
            return {
                "success": bool(text_blob or links),
                "engine": engine,
                "query": query,
                "url": target_url,
                "text": text_blob[:20000],
                "links": links,
                "domains": self._extract_domains_from_links(links),
                "timestamp": datetime.now().isoformat(),
            }
        except Exception as e:
            logger.error(f"Headless assistant scrape failed for {engine}: {e}")
            return {
                "success": False,
                "engine": engine,
                "query": query,
                "url": target_url,
                "error": str(e),
                "timestamp": datetime.now().isoformat(),
            }
        finally:
            if browser is not None:
                try:
                    browser.close()
                except Exception:
                    pass

    def _extract_competitors_from_assistant_context(
        self,
        topic: str,
        assistant_sources: List[Dict[str, Any]],
        num_competitors: int,
        user_id: str,
    ) -> Dict[str, Any]:
        source_text = "\n\n".join(
            str(src.get("text", "")).strip()
            for src in assistant_sources
            if src.get("success") and src.get("text")
        )[:30000]
        source_links: List[str] = []
        seen = set()
        for src in assistant_sources:
            for link in src.get("links", []):
                if link not in seen:
                    seen.add(link)
                    source_links.append(link)
        link_sample = "\n".join(source_links[:120])

        if not source_text and not source_links:
            return {"success": False, "competitors": [], "count": 0, "method": "assistant-headless"}

        if self.ollama_executor:
            system_prompt = f"""You are a competitive intelligence analyst for user {user_id}.
Given AI-search answer text and cited links for a query topic, extract real competitor companies/websites.
Return STRICT JSON:
{{
  "competitors": [
    {{
      "name": "company name",
      "website": "https://example.com",
      "description": "short description",
      "relevance": 0-100,
      "reasoning": "short reason"
    }}
  ]
}}
Rules:
- Prefer entries with a real website/domain from links.
- Do not include search engines, social networks, dictionaries, or content platforms.
- Keep at most {num_competitors} entries.
- Topic: {topic}
"""
            user_content = f"""Assistant answer text:
{source_text}

Candidate links:
{link_sample}
"""
            try:
                result = self.ollama_executor._safe_chat(
                    system_prompt,
                    user_content,
                    operation_name="assistant_competitor_extraction",
                )
                if result.get("success"):
                    parsed = parse_ollama_json(result.get("content", ""))
                    competitors = parsed.get("competitors", []) if isinstance(parsed, dict) else []
                    cleaned = []
                    for comp in competitors:
                        if not isinstance(comp, dict):
                            continue
                        website = self._normalize_url(str(comp.get("website", "")).strip()) if comp.get("website") else ""
                        domain = self._extract_domain(website) if website else ""
                        if domain and self._is_excluded_candidate(domain, ""):
                            continue
                        name = str(comp.get("name", "")).strip() or domain
                        if not name:
                            continue
                        cleaned.append(
                            {
                                "name": name,
                                "website": website,
                                "description": str(comp.get("description", "")).strip(),
                                "relevance": int(comp.get("relevance", 0) or 0),
                                "reasoning": str(comp.get("reasoning", "")).strip(),
                            }
                        )
                    cleaned = sorted(cleaned, key=lambda x: x.get("relevance", 0), reverse=True)[:num_competitors]
                    return {
                        "success": True,
                        "competitors": cleaned,
                        "count": len(cleaned),
                        "method": "assistant-headless-ollama",
                    }
            except Exception as e:
                logger.warning(f"Ollama assistant extraction failed: {e}")

        heuristic_competitors: List[Dict[str, Any]] = []
        for src in assistant_sources:
            for domain in src.get("domains", []):
                if self._is_excluded_candidate(domain, ""):
                    continue
                heuristic_competitors.append(
                    {
                        "name": domain,
                        "website": f"https://{domain}",
                        "description": f"Detected from {src.get('engine', 'assistant')} assistant links",
                        "relevance": 50,
                        "reasoning": "Domain appeared in assistant cited links",
                    }
                )

        deduped: Dict[str, Dict[str, Any]] = {}
        for comp in heuristic_competitors:
            key = comp["name"].lower()
            if key not in deduped:
                deduped[key] = comp
        cleaned = list(deduped.values())[:num_competitors]
        return {
            "success": True,
            "competitors": cleaned,
            "count": len(cleaned),
            "method": "assistant-headless-heuristic",
        }

    def _discover_from_topic_headless(
        self,
        topic_input: str,
        num_competitors: int,
        user_id: str,
    ) -> Dict[str, Any]:
        topic = self._normalize_topic(topic_input)
        if not topic:
            return {
                "success": False,
                "url": topic_input,
                "error": "Topic input is empty.",
                "timestamp": datetime.now().isoformat(),
            }

        assistant_sources = [
            self._scrape_assistant_results_headless(topic, "bing"),
            self._scrape_assistant_results_headless(topic, "google"),
        ]
        extraction = self._extract_competitors_from_assistant_context(
            topic=topic,
            assistant_sources=assistant_sources,
            num_competitors=num_competitors,
            user_id=user_id,
        )
        competitors = extraction.get("competitors", [])
        count = len(competitors)
        avg_relevance = int(sum(c.get("relevance", 0) for c in competitors) / count) if count else 0
        competitor_csv = "\n".join(
            comp.get("website", comp.get("name", ""))
            for comp in competitors
            if comp.get("website") or comp.get("name")
        )

        return {
            "success": bool(count),
            "url": topic_input,
            "user_id": user_id,
            "mode": "topic-ai-headless",
            "is_competitor_page": bool(count),
            "relevance_score": avg_relevance,
            "reasoning": (
                f"Extracted {count} competitors from headless assistant sources."
                if count
                else "No competitors extracted from headless assistant sources."
            ),
            "competitors": competitors,
            "competitor_count": count,
            "competitor_csv": competitor_csv,
            "metadata": {
                "topic": topic,
                "assistant_sources": [
                    {
                        "engine": src.get("engine"),
                        "success": src.get("success"),
                        "error": src.get("error"),
                        "link_count": len(src.get("links", [])),
                        "text_length": len(src.get("text", "")),
                    }
                    for src in assistant_sources
                ],
                "extraction_method": extraction.get("method"),
            },
            "timestamp": datetime.now().isoformat(),
        }
    
    def _scrape_url(self, url: str) -> Dict[str, Any]:
        """
        Scrape content from provided URL.
        
        Returns: {
            "success": bool,
            "url": str,
            "title": str,
            "text": str,
            "html": str,
            "error": str (if failed)
        }
        """
        try:
            logger.info(f"Scraping URL: {url}")
            
            # Validate URL format
            parsed = urlparse(url)
            if not parsed.scheme:
                url = f"https://{url}"
                logger.info(f"Added https scheme: {url}")
            
            response = requests.get(url, headers=self.user_agent, timeout=self.timeout)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Extract title
            title_tag = soup.find('title')
            title = title_tag.get_text(strip=True) if title_tag else "No title found"

            # Collect outbound links for article-driven competitor mining
            outbound_links: List[str] = []
            seen_links = set()
            for anchor in soup.find_all("a", href=True):
                href = str(anchor.get("href", "")).strip()
                if not href or href.startswith("#") or href.startswith("javascript:") or href.startswith("mailto:"):
                    continue
                absolute = urljoin(url, href)
                if not absolute.startswith(("http://", "https://")):
                    continue
                if absolute in seen_links:
                    continue
                seen_links.add(absolute)
                outbound_links.append(absolute)
                if len(outbound_links) >= 250:
                    break
            
            # Remove script and style elements
            for script in soup(["script", "style"]):
                script.decompose()
            
            # Extract text
            text = soup.get_text(separator='\n', strip=True)
            
            # Limit text size for analysis
            text = text[:10000]  # First 10K chars
            
            logger.info(f"Successfully scraped {len(text)} characters from {url}")
            
            return {
                "success": True,
                "url": url,
                "title": title,
                "text": text,
                "html": response.content.decode('utf-8', errors='ignore')[:5000],
                "links": outbound_links,
                "timestamp": datetime.now().isoformat()
            }
        
        except requests.exceptions.MissingSchema:
            error = f"Invalid URL format: {url}"
            logger.error(error)
            return {
                "success": False,
                "url": url,
                "error": error,
                "timestamp": datetime.now().isoformat()
            }
        except requests.exceptions.ConnectionError:
            error = f"Failed to connect to {url}"
            logger.error(error)
            return {
                "success": False,
                "url": url,
                "error": error,
                "timestamp": datetime.now().isoformat()
            }
        except requests.exceptions.Timeout:
            error = f"Request timeout for {url} (>{self.timeout}s)"
            logger.error(error)
            return {
                "success": False,
                "url": url,
                "error": error,
                "timestamp": datetime.now().isoformat()
            }
        except Exception as e:
            error = f"Failed to scrape {url}: {str(e)}"
            logger.error(error)
            return {
                "success": False,
                "url": url,
                "error": error,
                "timestamp": datetime.now().isoformat()
            }

    def _normalize_url(self, url: str) -> str:
        cleaned = url.strip()
        if not cleaned:
            return cleaned
        parsed = urlparse(cleaned)
        if not parsed.scheme:
            return f"https://{cleaned}"
        return cleaned

    def _looks_like_url(self, value: str) -> bool:
        candidate = value.strip()
        if not candidate:
            return False
        if candidate.startswith(("http://", "https://")):
            return True
        if " " in candidate:
            return False
        parsed = urlparse(f"https://{candidate}")
        return "." in parsed.netloc and len(parsed.netloc.split(".")[-1]) >= 2

    def _normalize_topic(self, topic: str) -> str:
        cleaned = topic.strip().replace("_", " ").replace("-", " ")
        cleaned = re.sub(r"\s+", " ", cleaned)
        return cleaned

    def _extract_topic_target_region(self, topic: str) -> Dict[str, str]:
        normalized = self._normalize_topic(topic).lower()
        focus_match = re.search(r"alternatives?\s+to\s+(.+)", normalized)
        if not focus_match:
            return {"target": "", "region": ""}
        focus_phrase = focus_match.group(1).strip()
        if " in " in focus_phrase:
            target, region = focus_phrase.split(" in ", 1)
            return {"target": target.strip(), "region": region.strip()}
        return {"target": focus_phrase, "region": ""}

    def _build_topic_queries(self, topic: str) -> List[str]:
        normalized = self._normalize_topic(topic)
        if not normalized:
            return []

        normalized_lower = normalized.lower()
        already_competitor_query = any(
            token in normalized_lower for token in ["alternative", "alternatives", "competitor", "competitors", "comparison"]
        )

        queries = [normalized]
        if not already_competitor_query:
            queries.extend(
                [
                    f"alternatives to {normalized}",
                    f"{normalized} alternatives",
                    f"{normalized} competitors",
                    f"top competitors of {normalized}",
                ]
            )
        if not already_competitor_query:
            queries.extend(
                [
                    f"best {normalized} alternatives",
                    f"{normalized} comparison",
                ]
            )

        # Enrich queries for platform-style prompts like "alternatives to daraz in pakistan".
        focus = self._extract_topic_target_region(normalized)
        target = focus.get("target", "")
        region = focus.get("region", "")
        if target:
            if region:
                queries.extend(
                    [
                        f"{target} competitors in {region}",
                        f"sites like {target} in {region}",
                        f"{target} alternatives in {region}",
                        f"{target} marketplace competitors in {region}",
                        f"{target} online shopping alternatives in {region}",
                    ]
                )
            else:
                queries.extend(
                    [
                        f"{target} competitors",
                        f"sites like {target}",
                        f"{target} alternatives",
                        f"{target} similar websites",
                        f"{target} marketplace competitors",
                    ]
                )

        deduped = []
        seen = set()
        for query in queries:
            q = query.strip()
            if not q:
                continue
            key = q.lower()
            if key in seen:
                continue
            seen.add(key)
            deduped.append(q)
        return deduped

    def _build_topic_seed_keywords(self, topic: str) -> List[str]:
        normalized = self._normalize_topic(topic).lower()
        tokens = re.findall(r"[a-z][a-z0-9-]{2,}", normalized)
        return [token for token in tokens if token not in self.stop_words][:12]

    def _build_topic_focus_terms(self, topic: str) -> List[str]:
        normalized = self._normalize_topic(topic).lower()
        if not normalized:
            return []
        focus_terms: List[str] = []

        focus = self._extract_topic_target_region(normalized)
        target = focus.get("target", "")
        region = focus.get("region", "")
        if target:
            focus_terms.append(target)
        if region:
            focus_terms.append(region)

        generic_terms = {"alternative", "alternatives", "competitor", "competitors", "comparison", "best", "top", "site", "sites"}
        token_fallback = [t for t in re.findall(r"[a-z][a-z0-9-]{2,}", normalized) if t not in self.stop_words]
        for token in token_fallback:
            if len(focus_terms) >= 4:
                break
            if token in generic_terms:
                continue
            if token not in focus_terms:
                focus_terms.append(token)

        return focus_terms[:4]

    def _is_low_value_url(self, url: str) -> bool:
        lower = (url or "").lower()
        if not lower.startswith(("http://", "https://")):
            return True
        low_value_patterns = [
            "/intent/", "/share", "bookmarklet", "utm_",
            "javascript:", "mailto:", "tel:", "/dictionary/", "/definition/"
        ]
        return any(pattern in lower for pattern in low_value_patterns)

    def _extract_domain(self, url: str) -> str:
        try:
            host = urlparse(url).netloc.lower()
            if host.startswith("www."):
                host = host[4:]
            return host
        except Exception:
            return ""

    def _domain_brand_label(self, domain: str) -> str:
        normalized = (domain or "").lower().strip(".")
        if not normalized:
            return ""
        parts = [part for part in normalized.split(".") if part]
        if not parts:
            return ""
        # First label is enough to collapse variants like daraz.pk / daraz.com / daraz.com.bd.
        return parts[0]

    def _is_same_brand_family(self, domain: str, seed_domain: str) -> bool:
        candidate_label = self._domain_brand_label(domain)
        seed_label = self._domain_brand_label(seed_domain)
        if not candidate_label or not seed_label:
            return False
        # Avoid over-filtering very short/common labels.
        if len(candidate_label) < 4 or len(seed_label) < 4:
            return False
        return candidate_label == seed_label

    def _extract_keywords(self, scraped_content: Dict[str, Any], max_terms: int = 10) -> List[str]:
        title = str(scraped_content.get("title", ""))
        text = str(scraped_content.get("text", ""))[:4000]
        combined = f"{title}\n{text}".lower()
        tokens = re.findall(r"[a-z][a-z0-9-]{2,}", combined)
        counts: Dict[str, int] = {}
        for token in tokens:
            if token in self.stop_words:
                continue
            counts[token] = counts.get(token, 0) + 1
        ranked = sorted(counts.items(), key=lambda item: item[1], reverse=True)
        return [term for term, _ in ranked[:max_terms]]

    def _build_search_queries(self, seed_url: str, scraped_content: Dict[str, Any], keywords: List[str]) -> List[str]:
        seed_domain = self._extract_domain(seed_url)
        domain_root = seed_domain.split(".")[0] if seed_domain else ""
        tld = seed_domain.split(".")[-1] if seed_domain else ""
        title = str(scraped_content.get("title", "")).strip()
        title_terms = [part for part in re.findall(r"[A-Za-z0-9][A-Za-z0-9-]{2,}", title)[:5]]
        keyword_block = " ".join(keywords[:4]).strip()
        inferred_region = ""
        if "pakistan" in keywords or tld == "pk":
            inferred_region = "pakistan"
        elif "india" in keywords or tld == "in":
            inferred_region = "india"
        elif "bangladesh" in keywords or tld == "bd":
            inferred_region = "bangladesh"

        queries = [
            f"{seed_domain} competitors",
            f"{seed_domain} alternatives",
            f"{domain_root} competitors",
            f"{domain_root} alternatives",
            f"alternatives to {domain_root}",
            f"sites like {domain_root}",
        ]
        if inferred_region and domain_root:
            queries.extend(
                [
                    f"alternatives to {domain_root} in {inferred_region}",
                    f"{domain_root} competitors in {inferred_region}",
                    f"best sites like {domain_root} in {inferred_region}",
                ]
            )
        if title_terms:
            queries.append(f"{' '.join(title_terms)} competitors")
            queries.append(f"{' '.join(title_terms)} alternatives")
        if keyword_block:
            queries.append(f"{keyword_block} competitors")
            queries.append(f"{keyword_block} alternatives")

        deduped = []
        seen = set()
        for query in queries:
            cleaned = query.strip()
            if not cleaned:
                continue
            key = cleaned.lower()
            if key in seen:
                continue
            seen.add(key)
            deduped.append(cleaned)
        return deduped

    def _unwrap_search_link(self, href: str) -> str:
        if not href:
            return ""
        if href.startswith("/"):
            href = urljoin("https://www.bing.com", href)
        if href.startswith("//"):
            href = f"https:{href}"
        if href.startswith("/l/?"):
            query = parse_qs(urlparse(href).query)
            target = query.get("uddg", [""])[0]
            return unquote(target) if target else ""
        if "duckduckgo.com/l/?" in href:
            query = parse_qs(urlparse(href).query)
            target = query.get("uddg", [""])[0]
            return unquote(target) if target else ""
        parsed = urlparse(href)
        if "bing.com" in parsed.netloc and parsed.path.startswith("/ck/a"):
            query = parse_qs(parsed.query)
            encoded_target = query.get("u", [""])[0]
            if encoded_target:
                # Bing often stores the destination URL as base64 in "u=a1<base64>".
                payload = encoded_target[2:] if encoded_target.startswith("a1") else encoded_target
                payload = payload.strip()
                try:
                    padded = payload + "=" * ((4 - len(payload) % 4) % 4)
                    decoded = base64.urlsafe_b64decode(padded.encode("utf-8")).decode("utf-8", errors="ignore")
                    if decoded.startswith(("http://", "https://")):
                        return decoded
                except Exception:
                    pass
                unquoted = unquote(encoded_target)
                if unquoted.startswith(("http://", "https://")):
                    return unquoted
        return href

    def _search_candidate_urls(
        self,
        queries: List[str],
        max_results_per_query: int = 8,
        seed_domain: str = "",
    ) -> List[Dict[str, str]]:
        candidates: List[Dict[str, str]] = []
        seen_urls = set()

        for query in queries[:10]:  # widen query window to surface more article sources
            query_terms = [
                token for token in re.findall(r"[a-z][a-z0-9-]{2,}", query.lower())
                if token not in self.stop_words
            ][:4]
            query_count = 0
            for engine, search_url in (("duckduckgo", self.search_url), ("bing", self.search_url_bing)):
                if query_count >= max_results_per_query:
                    break
                try:
                    response = requests.get(
                        search_url,
                        params={"q": query},
                        headers=self.user_agent,
                        timeout=self.timeout,
                    )
                    response.raise_for_status()
                except Exception as e:
                    logger.warning(f"{engine} search request failed for query '{query}': {e}")
                    continue

                soup = BeautifulSoup(response.content, "html.parser")
                if engine == "duckduckgo":
                    result_links = soup.select("a.result__a")
                else:
                    result_links = soup.select("li.b_algo h2 a")
                if not result_links:
                    result_links = soup.select("a[href]")

                for anchor in result_links:
                    raw_href = anchor.get("href", "")
                    candidate_url = self._unwrap_search_link(raw_href)
                    if not candidate_url.startswith(("http://", "https://")):
                        continue
                    if self._is_low_value_url(candidate_url):
                        continue
                    if candidate_url in seen_urls:
                        continue
                    title = anchor.get_text(" ", strip=True)[:180]
                    relevance_blob = f"{title} {candidate_url}".lower()
                    if query_terms and not any(term in relevance_blob for term in query_terms):
                        continue

                    domain = self._extract_domain(candidate_url)
                    if self._is_excluded_candidate(domain, seed_domain):
                        continue

                    seen_urls.add(candidate_url)
                    candidates.append(
                        {
                            "url": candidate_url,
                            "title": title,
                            "query": query,
                            "engine": engine,
                        }
                    )
                    query_count += 1
                    if query_count >= max_results_per_query:
                        break

            if query_count < max(2, max_results_per_query // 2):
                # Fallback to jina.ai mirror of DDG results for environments where direct SERP HTML is blocked.
                try:
                    jina_url = f"https://r.jina.ai/http://duckduckgo.com/?q={quote_plus(query)}"
                    jina_response = requests.get(jina_url, headers=self.user_agent, timeout=self.timeout)
                    jina_response.raise_for_status()
                    markdown = jina_response.text
                    for match in re.finditer(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", markdown):
                        title = (match.group(1) or "").strip()[:180]
                        candidate_url = (match.group(2) or "").strip()
                        if "duckduckgo.com/" in candidate_url:
                            continue
                        if candidate_url in seen_urls:
                            continue
                        if self._is_low_value_url(candidate_url):
                            continue
                        relevance_blob = f"{title} {candidate_url}".lower()
                        if query_terms and not any(term in relevance_blob for term in query_terms):
                            continue
                        domain = self._extract_domain(candidate_url)
                        if self._is_excluded_candidate(domain, seed_domain):
                            continue
                        seen_urls.add(candidate_url)
                        candidates.append(
                            {
                                "url": candidate_url,
                                "title": title,
                                "query": query,
                                "engine": "jina-ddg",
                            }
                        )
                        query_count += 1
                        if query_count >= max_results_per_query:
                            break
                    if query_count < max_results_per_query:
                        # DDG mirror often lists result domains directly even when full URLs are hidden.
                        for domain_match in re.finditer(r"\n\d+\.\s+([a-z0-9.-]+\.[a-z]{2,})(?:\s|\[)", markdown, flags=re.IGNORECASE):
                            domain = (domain_match.group(1) or "").lower().strip(".")
                            if domain.startswith("www."):
                                domain = domain[4:]
                            if not domain or self._is_excluded_candidate(domain, seed_domain):
                                continue
                            candidate_url = f"https://{domain}"
                            if candidate_url in seen_urls:
                                continue
                            if self._is_low_value_url(candidate_url):
                                continue
                            relevance_blob = f"{domain} {candidate_url}".lower()
                            if query_terms and not any(term in relevance_blob for term in query_terms):
                                continue
                            seen_urls.add(candidate_url)
                            candidates.append(
                                {
                                    "url": candidate_url,
                                    "title": domain,
                                    "query": query,
                                    "engine": "jina-ddg-domain",
                                }
                            )
                            query_count += 1
                            if query_count >= max_results_per_query:
                                break
                except Exception as e:
                    logger.warning(f"jina-ddg search failed for query '{query}': {e}")

            if query_count == 0:
                # Fallback for bot-protected HTML SERPs: use Bing RSS feed.
                try:
                    rss_response = requests.get(
                        self.search_url_bing,
                        params={"q": query, "format": "rss"},
                        headers=self.user_agent,
                        timeout=self.timeout,
                    )
                    rss_response.raise_for_status()
                    rss_root = ET.fromstring(rss_response.content)
                    for item in rss_root.findall(".//item"):
                        candidate_url = (item.findtext("link") or "").strip()
                        if not candidate_url.startswith(("http://", "https://")):
                            continue
                        if candidate_url in seen_urls:
                            continue
                        domain = self._extract_domain(candidate_url)
                        if self._is_excluded_candidate(domain, seed_domain):
                            continue
                        seen_urls.add(candidate_url)
                        candidates.append(
                            {
                                "url": candidate_url,
                                "title": (item.findtext("title") or "")[:180],
                                "query": query,
                                "engine": "bing-rss",
                            }
                        )
                        query_count += 1
                        if query_count >= max_results_per_query:
                            break
                except Exception as e:
                    logger.warning(f"bing-rss search failed for query '{query}': {e}")

        return candidates

    def _is_excluded_candidate(self, domain: str, seed_domain: str) -> bool:
        if not domain:
            return True
        if domain == seed_domain:
            return True
        if seed_domain and self._is_same_brand_family(domain, seed_domain):
            return True
        if seed_domain and (domain.endswith(f".{seed_domain}") or seed_domain.endswith(f".{domain}")):
            return True
        for excluded in self.excluded_domains:
            if domain == excluded or domain.endswith(f".{excluded}"):
                return True
        return False

    def _heuristic_candidate_relevance(
        self,
        seed_domain: str,
        seed_keywords: List[str],
        candidate_scraped: Dict[str, Any],
    ) -> Dict[str, Any]:
        candidate_url = str(candidate_scraped.get("url", ""))
        candidate_domain = self._extract_domain(candidate_url)
        text = str(candidate_scraped.get("text", "")).lower()
        title = str(candidate_scraped.get("title", ""))

        if self._is_excluded_candidate(candidate_domain, seed_domain):
            return {"is_relevant": False, "relevance_score": 0, "reasoning": "Excluded domain", "summary": ""}

        overlap = 0
        for keyword in seed_keywords[:8]:
            if keyword and keyword in text:
                overlap += 1

        competitive_signals = ["alternative", "competitor", "compare", "vs", "market", "leader", "platform"]
        signal_hits = sum(1 for signal in competitive_signals if signal in text)
        score = min(100, overlap * 10 + signal_hits * 8)
        is_relevant = score >= 30 and len(text) >= 300 and overlap >= 1

        return {
            "is_relevant": is_relevant,
            "relevance_score": score,
            "reasoning": f"keyword_overlap={overlap}, competitive_signals={signal_hits}",
            "summary": title[:180],
        }

    def _validate_candidate_relevance(
        self,
        seed_url: str,
        seed_scraped: Dict[str, Any],
        seed_keywords: List[str],
        candidate_scraped: Dict[str, Any],
        user_id: str,
    ) -> Dict[str, Any]:
        seed_domain = self._extract_domain(seed_url)
        if not self.ollama_executor:
            return self._heuristic_candidate_relevance(seed_domain, seed_keywords, candidate_scraped)

        candidate_url = str(candidate_scraped.get("url", ""))
        candidate_title = str(candidate_scraped.get("title", ""))
        candidate_text = str(candidate_scraped.get("text", ""))[:2000]
        seed_title = str(seed_scraped.get("title", ""))
        keyword_hint = ", ".join(seed_keywords[:8])

        system_prompt = f"""You are a competitor verification analyst for user {user_id}.
Given a seed business website and a candidate website, decide if the candidate is a real competitor.
Return STRICT JSON:
{{
  "is_relevant": true/false,
  "relevance_score": 0-100,
  "reasoning": "short reason",
  "summary": "short description of candidate business"
}}"""

        user_content = f"""Seed website: {seed_url}
Seed title: {seed_title}
Seed keyword hints: {keyword_hint}

Candidate website: {candidate_url}
Candidate title: {candidate_title}
Candidate text sample:
{candidate_text}
"""
        try:
            result = self.ollama_executor._safe_chat(
                system_prompt,
                user_content,
                operation_name="competitor_candidate_validation",
            )
            if result.get("success"):
                parsed = parse_ollama_json(result.get("content", ""))
                return {
                    "is_relevant": bool(parsed.get("is_relevant", False)),
                    "relevance_score": int(parsed.get("relevance_score", 0) or 0),
                    "reasoning": str(parsed.get("reasoning", "")),
                    "summary": str(parsed.get("summary", candidate_title)),
                }
        except Exception as e:
            logger.warning(f"Ollama relevance validation failed for {candidate_url}: {e}")

        return self._heuristic_candidate_relevance(seed_domain, seed_keywords, candidate_scraped)
    
    def _is_competitor_page(self, scraped_content: Dict[str, Any], user_id: str) -> Dict[str, Any]:
        """
        Use Ollama to determine if page contains competitor information.
        
        Returns: {
            "is_competitor_page": bool,
            "relevance_score": 0-100,
            "reasoning": str
        }
        """
        if not self.ollama_executor:
            logger.warn("Ollama executor not available, using heuristic detection")
            return self._heuristic_competitor_detection(scraped_content)
        
        text_sample = scraped_content.get("text", "")[:2000]
        title = scraped_content.get("title", "")
        
        system_prompt = f"""You are a competitive intelligence analyst for user {user_id}.
Analyze if this web page contains information about competitors, market analysis, or industry comparison.
Return JSON: {{"is_competitor_page": true/false, "relevance_score": 0-100, "reasoning": "brief explanation"}}

Competitor pages typically mention:
- Company names and their products/services
- Market positions and rankings
- Feature comparisons
- Industry analysis
- Competitive landscape
- Market trends"""
        
        user_content = f"""Page Title: {title}

Content Sample:
{text_sample}

Is this page about competitors or competitive landscape?"""
        
        try:
            result = self.ollama_executor._safe_chat(
                system_prompt, user_content, operation_name="competitor_page_detection"
            )
            
            if result["success"]:
                try:
                    parsed = parse_ollama_json(result["content"])
                    logger.info(
                        "Page classification completed",
                        extra={
                            "is_competitor_page": parsed.get("is_competitor_page"),
                            "relevance_score": parsed.get("relevance_score")
                        }
                    )
                    return parsed
                except json.JSONDecodeError:
                    logger.warn("Could not parse page detection response")
                    return self._heuristic_competitor_detection(scraped_content)
            else:
                return self._heuristic_competitor_detection(scraped_content)
        
        except Exception as e:
            logger.error(f"Error in page detection: {str(e)}")
            return self._heuristic_competitor_detection(scraped_content)
    
    def _heuristic_competitor_detection(self, scraped_content: Dict[str, Any]) -> Dict[str, Any]:
        """Fallback heuristic detection without Ollama."""
        text = scraped_content.get("text", "").lower()
        title = scraped_content.get("title", "").lower()
        
        competitor_keywords = [
            "competitor", "comparison", "vs ", "versus", "alternative",
            "market", "industry", "ranking", "leader", "share",
            "analysis", "benchmarks", "review", "competition",
            "leading companies", "top platforms", "ecosystem"
        ]
        
        score = 0
        matches = []
        
        for keyword in competitor_keywords:
            if keyword in text or keyword in title:
                score += 10
                matches.append(keyword)
        
        score = min(100, score)
        
        return {
            "is_competitor_page": score >= 40,
            "relevance_score": score,
            "reasoning": f"Found {len(matches)} competitor-related keywords: {', '.join(set(matches[:3]))}"
        }
    
    def _extract_competitors(
        self,
        scraped_content: Dict[str, Any],
        num_competitors: int,
        user_id: str
    ) -> Dict[str, Any]:
        """
        Extract competitor information from scraped content.
        
        Args:
            scraped_content: Content from scraping
            num_competitors: Number of competitors to extract (1-10)
            user_id: User ID for tracking
        
        Returns: {
            "competitors": [
                {"name": str, "description": str, "relevance": int}
            ],
            "count": int
        }
        """
        num_competitors = max(1, min(10, num_competitors))  # Clamp to 1-10
        
        if not self.ollama_executor:
            return self._heuristic_extract_competitors(scraped_content, num_competitors)
        
        text_sample = scraped_content.get("text", "")[:3000]
        
        system_prompt = f"""You are a competitive intelligence analyst for user {user_id}.
Extract the top {num_competitors} competitors from this content.
Return JSON: {{
    "competitors": [
        {{"name": "Company Name", "description": "brief description", "relevance": 0-100}}
    ]
}}

Rules:
- Only extract actual companies/products, not generic terms
- Include only companies mentioned in the text
- Relevance score: how prominent they are in the content
- Maximum {num_competitors} competitors"""
        
        user_content = f"""Content:
{text_sample}

Extract the top {num_competitors} competitors mentioned."""
        
        try:
            result = self.ollama_executor._safe_chat(
                system_prompt, user_content, operation_name="competitor_extraction"
            )
            
            if result["success"]:
                try:
                    parsed = parse_ollama_json(result["content"])
                    count = len(parsed.get("competitors", []))
                    logger.info(
                        "Competitors extracted",
                        extra={"user_id": user_id, "count": count}
                    )
                    return {
                        "success": True,
                        "competitors": parsed.get("competitors", []),
                        "count": count,
                        "method": "ollama"
                    }
                except json.JSONDecodeError:
                    logger.warn("Could not parse competitor extraction response")
                    return self._heuristic_extract_competitors(scraped_content, num_competitors)
            else:
                return self._heuristic_extract_competitors(scraped_content, num_competitors)
        
        except Exception as e:
            logger.error(f"Error in competitor extraction: {str(e)}")
            return self._heuristic_extract_competitors(scraped_content, num_competitors)
    
    def _heuristic_extract_competitors(
        self,
        scraped_content: Dict[str, Any],
        num_competitors: int
    ) -> Dict[str, Any]:
        """Fallback heuristic competitor extraction without Ollama."""
        text = scraped_content.get("text", "")
        
        # Simple extraction: look for capitalized terms (company names)
        words = text.split()
        potential_companies = []
        
        for i, word in enumerate(words):
            if word[0].isupper() and len(word) > 3 and word not in ["The", "This", "That", "These"]:
                # Look for context words after company names
                context = " ".join(words[i:min(i+5, len(words))])
                potential_companies.append({
                    "name": word,
                    "description": context[:100],
                    "relevance": 50
                })
        
        # Remove duplicates and limit
        seen = set()
        unique = []
        for comp in potential_companies:
            if comp["name"] not in seen:
                seen.add(comp["name"])
                unique.append(comp)
        
        return {
            "success": True,
            "competitors": unique[:num_competitors],
            "count": len(unique[:num_competitors]),
            "method": "heuristic"
        }

    def _discover_from_seed_url(
        self,
        seed_url_input: str,
        num_competitors: int,
        user_id: str,
    ) -> Dict[str, Any]:
        logger.info("🌐 Normalizing seed URL...")
        normalized_seed_url = self._normalize_url(seed_url_input)
        
        logger.info("📥 Scraping seed website...")
        scraped = self._scrape_url(normalized_seed_url)
        if not scraped.get("success"):
            logger.error(f"❌ Failed to scrape: {scraped.get('error')}")
            return {
                "success": False,
                "url": seed_url_input,
                "error": scraped.get("error"),
                "timestamp": datetime.now().isoformat(),
            }

        seed_url = scraped.get("url", normalized_seed_url)
        seed_domain = self._extract_domain(seed_url)
        
        logger.info("🔑 Extracting keywords from content...")
        seed_keywords = self._extract_keywords(scraped)
        logger.info(f"📊 Found {len(seed_keywords)} keywords: {', '.join(seed_keywords[:5])}")
        
        logger.info("🔎 Building search queries...")
        queries = self._build_search_queries(seed_url, scraped, seed_keywords)
        logger.info(f"📝 Generated {len(queries)} search queries")
        
        logger.info("🌍 Searching for competitor candidates...")
        search_candidates = self._search_candidate_urls(
            queries,
            max_results_per_query=max(6, num_competitors * 2),
            seed_domain=seed_domain,
        )
        logger.info(f"🎯 Found {len(search_candidates)} candidate URLs")

        verified_by_domain: Dict[str, Dict[str, Any]] = {}
        considered = 0

        logger.info("✅ Verifying candidate relevance...")
        for idx, candidate in enumerate(search_candidates, 1):
            candidate_url = candidate.get("url", "").strip()
            candidate_domain = self._extract_domain(candidate_url)
            if self._is_excluded_candidate(candidate_domain, seed_domain):
                continue

            considered += 1
            logger.info(f"🔍 [{idx}/{len(search_candidates)}] Checking: {candidate_domain}")
            
            candidate_scraped = self._scrape_url(candidate_url)
            if not candidate_scraped.get("success"):
                logger.info(f"⚠️  Skipped (scrape failed): {candidate_domain}")
                continue

            relevance = self._validate_candidate_relevance(
                seed_url=seed_url,
                seed_scraped=scraped,
                seed_keywords=seed_keywords,
                candidate_scraped=candidate_scraped,
                user_id=user_id,
            )
            if not relevance.get("is_relevant", False):
                logger.info(f"⚠️  Skipped (not relevant): {candidate_domain}")
                continue

            logger.info(f"✅ Verified: {candidate_domain} (score: {relevance.get('relevance_score', 0)})")
            
            normalized_domain = self._extract_domain(candidate_scraped.get("url", candidate_url))
            if not normalized_domain:
                continue

            competitor_entry = {
                "name": normalized_domain,
                "website": candidate_scraped.get("url", candidate_url),
                "description": relevance.get("summary") or candidate_scraped.get("title", ""),
                "relevance": int(relevance.get("relevance_score", 0) or 0),
                "reasoning": relevance.get("reasoning", ""),
                "source_query": candidate.get("query", ""),
            }

            existing = verified_by_domain.get(normalized_domain)
            if existing is None or competitor_entry["relevance"] > existing["relevance"]:
                verified_by_domain[normalized_domain] = competitor_entry

        competitors = sorted(
            verified_by_domain.values(),
            key=lambda comp: comp.get("relevance", 0),
            reverse=True,
        )[:num_competitors]

        count = len(competitors)
        average_relevance = int(sum(comp.get("relevance", 0) for comp in competitors) / count) if count else 0
        competitor_csv = "\n".join(
            comp.get("website", comp.get("name", ""))
            for comp in competitors
            if comp.get("website") or comp.get("name")
        )

        return {
            "success": True,
            "url": seed_url,
            "user_id": user_id,
            "mode": "seed-url",
            "is_competitor_page": count > 0,
            "relevance_score": average_relevance,
            "reasoning": (
                f"Verified {count} relevant competitors from {considered} scraped candidates."
                if count
                else "No relevant competitors verified from search results."
            ),
            "competitors": competitors,
            "competitor_count": count,
            "competitor_csv": competitor_csv,
            "metadata": {
                "seed_title": scraped.get("title"),
                "seed_domain": seed_domain,
                "seed_keywords": seed_keywords,
                "search_queries": queries,
                "candidates_found": len(search_candidates),
                "candidates_considered": considered,
                "text_length": len(scraped.get("text", "")),
                "scrape_timestamp": scraped.get("timestamp"),
            },
            "timestamp": datetime.now().isoformat(),
        }

    def _discover_from_topic(
        self,
        topic_input: str,
        num_competitors: int,
        user_id: str,
    ) -> Dict[str, Any]:
        logger.info("📚 Processing topic-based discovery...")
        topic = self._normalize_topic(topic_input)
        if not topic:
            logger.error("❌ Topic input is empty")
            return {
                "success": False,
                "url": topic_input,
                "error": "Topic input is empty.",
                "timestamp": datetime.now().isoformat(),
            }

        logger.info("🔎 Building topic search queries...")
        queries = self._build_topic_queries(topic)
        logger.info(f"📝 Generated {len(queries)} queries")
        
        logger.info("🌍 Searching for competitor articles...")
        search_candidates = self._search_candidate_urls(queries, max_results_per_query=max(12, num_competitors * 4))
        logger.info(f"📄 Found {len(search_candidates)} article candidates")
        # Compute source counts and top article list for debugging/inspection
        sources_count = {}
        for c in search_candidates:
            eng = c.get("engine", "unknown")
            sources_count[eng] = sources_count.get(eng, 0) + 1
        top_articles = [c.get("url") for c in search_candidates][:40]
        focus_terms = self._build_topic_focus_terms(topic)
        topic_focus = self._extract_topic_target_region(topic)
        target_tokens = [
            token for token in re.findall(r"[a-z][a-z0-9-]{2,}", topic_focus.get("target", ""))
            if token not in self.stop_words
        ]
        region_tokens = [
            token for token in re.findall(r"[a-z][a-z0-9-]{2,}", topic_focus.get("region", ""))
            if token not in self.stop_words
        ]
        seed_keywords = self._build_topic_seed_keywords(topic)
        seed_context = {"title": topic, "text": topic}

        domain_stats: Dict[str, Dict[str, Any]] = {}
        article_count = 0
        usable_articles = 0

        logger.info("📖 Analyzing articles for competitor mentions...")
        for idx, article in enumerate(search_candidates[:20], 1):
            article_url = article.get("url", "").strip()
            if self._is_low_value_url(article_url):
                continue
            title_blob = f"{article.get('title', '')} {article_url}".lower()
            if focus_terms and not any(term in title_blob for term in focus_terms):
                continue

            logger.info(f"📄 [{idx}/20] Scraping article: {article_url[:60]}...")
            article_scraped = self._scrape_url(article_url)
            if not article_scraped.get("success"):
                logger.info(f"⚠️  Skipped (scrape failed)")
                continue

            article_count += 1
            page_eval = self._is_competitor_page(article_scraped, user_id)
            page_relevance = int(page_eval.get("relevance_score", 0) or 0)
            if not page_eval.get("is_competitor_page", False) and page_relevance < 20:
                logger.info(f"⚠️  Skipped (not competitor page)")
                continue

            usable_articles += 1
            logger.info(f"✅ Usable article (relevance: {page_relevance})")
            
            for keyword in self._extract_keywords(article_scraped, max_terms=6):
                if keyword not in seed_keywords and len(seed_keywords) < 20:
                    seed_keywords.append(keyword)

            seen_domains_in_article = set()
            article_domain = self._extract_domain(article_scraped.get("url", article_url))
            for link in article_scraped.get("links", []):
                if self._is_low_value_url(link):
                    continue
                candidate_domain = self._extract_domain(link)
                if any(token in candidate_domain for token in target_tokens if len(token) >= 4):
                    continue
                if article_domain and (
                    candidate_domain == article_domain
                    or candidate_domain.endswith(f".{article_domain}")
                    or article_domain.endswith(f".{candidate_domain}")
                ):
                    continue
                if self._is_excluded_candidate(candidate_domain, ""):
                    continue
                if candidate_domain in seen_domains_in_article:
                    continue
                seen_domains_in_article.add(candidate_domain)

                entry = domain_stats.get(candidate_domain)
                if entry is None:
                    domain_stats[candidate_domain] = {
                        "domain": candidate_domain,
                        "website": link,
                        "article_hits": 1,
                        "best_article_relevance": page_relevance,
                        "source_articles": [article_url],
                    }
                    continue

                entry["article_hits"] += 1
                entry["best_article_relevance"] = max(entry["best_article_relevance"], page_relevance)
                if article_url not in entry["source_articles"]:
                    entry["source_articles"].append(article_url)

        logger.info(f"📊 Extracted {len(domain_stats)} candidate domains from {usable_articles} articles")

        ranked_domains = sorted(
            domain_stats.values(),
            key=lambda item: (item["article_hits"], item["best_article_relevance"]),
            reverse=True,
        )

        verified_competitors: List[Dict[str, Any]] = []
        logger.info("✅ Verifying candidate competitors...")
        for idx, candidate in enumerate(ranked_domains[: max(20, num_competitors * 6)], 1):
            logger.info(f"🔍 [{idx}] Verifying: {candidate['domain']}")
            
            candidate_scraped = self._scrape_url(candidate["website"])
            if not candidate_scraped.get("success"):
                logger.info(f"⚠️  Skipped (scrape failed)")
                continue

            relevance = self._validate_candidate_relevance(
                seed_url=topic,
                seed_scraped=seed_context,
                seed_keywords=seed_keywords,
                candidate_scraped=candidate_scraped,
                user_id=user_id,
            )

            is_relevant = bool(relevance.get("is_relevant", False))
            article_hits = int(candidate.get("article_hits", 0))
            if not is_relevant:
                logger.info(f"⚠️  Skipped (not relevant)")
                continue

            base_relevance = int(relevance.get("relevance_score", 0) or 0)
            candidate_text = str(candidate_scraped.get("text", "")).lower()
            candidate_domain = self._extract_domain(candidate_scraped.get("url", candidate["website"]))
            if region_tokens and not any(token in candidate_text or token in candidate_domain for token in region_tokens):
                if article_hits < 2 and base_relevance < 60:
                    logger.info(f"⚠️  Skipped (region mismatch)")
                    continue

            relevance_score = base_relevance + article_hits * 8
            logger.info(f"✅ Verified: {candidate['domain']} (score: {relevance_score})")
            
            verified_competitors.append(
                {
                    "name": candidate["domain"],
                    "website": candidate_scraped.get("url", candidate["website"]),
                    "description": relevance.get("summary") or candidate_scraped.get("title", ""),
                    "relevance": min(100, relevance_score),
                    "reasoning": f"{relevance.get('reasoning', '')}; article_hits={article_hits}",
                    "source_articles": candidate.get("source_articles", []),
                }
            )
            if len(verified_competitors) >= num_competitors:
                break

        competitors = sorted(verified_competitors, key=lambda comp: comp.get("relevance", 0), reverse=True)[:num_competitors]
        count = len(competitors)
        average_relevance = int(sum(comp.get("relevance", 0) for comp in competitors) / count) if count else 0
        competitor_csv = "\n".join(
            comp.get("website", comp.get("name", ""))
            for comp in competitors
            if comp.get("website") or comp.get("name")
        )

        return {
            "success": True,
            "url": topic_input,
            "user_id": user_id,
            "mode": "topic-articles",
            "is_competitor_page": count > 0,
            "relevance_score": average_relevance,
            "reasoning": (
                f"Verified {count} relevant competitors from {usable_articles} scraped articles."
                if count
                else "No relevant competitors verified from article scraping."
            ),
            "competitors": competitors,
            "competitor_count": count,
            "competitor_csv": competitor_csv,
            "metadata": {
                "topic": topic,
                "seed_keywords": seed_keywords,
                "search_queries": queries,
                "articles_found": len(search_candidates),
                "articles_scraped": article_count,
                "articles_used": usable_articles,
                "candidate_domains_found": len(domain_stats),
                "sources": sources_count,
                "top_articles": top_articles[:20],
            },
            "timestamp": datetime.now().isoformat(),
        }
    
    def discover_from_link(
        self,
        url: str,
        num_competitors: int = 5,
        user_id: str = "system",
        prefer_ai_headless: bool = True,
    ) -> Dict[str, Any]:
        """
        Main method: Discover competitors from either:
        - a website URL seed, or
        - a topic/search phrase (e.g., "alternatives-to-daraz-in-pakistan").

        URL mode:
        - Scrape seed site context -> search competitors -> verify by scraping.

        Topic mode:
        - Search and scrape competitor-list articles -> mine outbound candidate domains ->
          verify each candidate with lightweight scraping.
        
        Args:
            url: User-provided URL or topic phrase
            num_competitors: How many competitors to extract (1-10)
            user_id: User ID for tracking and isolation
            prefer_ai_headless: For topic inputs, first try headless AI-answer scraping
        
        Returns: {
            "success": bool,
            "url": str,
            "is_competitor_page": bool,
            "relevance_score": int,
            "competitors": [list of competitors],
            "competitor_count": int,
            "metadata": {scrape details},
            "timestamp": str
        }
        """
        logger.info("🚀 Starting competitor discovery...")
        logger.info(f"📝 Input: {url}")
        logger.info(f"🎯 Target: {num_competitors} competitors")
        
        num_competitors = max(1, min(10, num_competitors))
        mode = "seed-url" if self._looks_like_url(url) else "topic-articles"
        logger.info(f"🔍 Detection mode: {mode}")

        if mode == "seed-url":
            result = self._discover_from_seed_url(url, num_competitors, user_id)
        else:
            if prefer_ai_headless:
                headless_result = self._discover_from_topic_headless(url, num_competitors, user_id)
                if headless_result.get("success") and headless_result.get("competitor_count", 0) > 0:
                    result = headless_result
                else:
                    fallback_result = self._discover_from_topic(url, num_competitors, user_id)
                    fallback_result.setdefault("metadata", {})
                    fallback_result["metadata"]["headless_attempt"] = {
                        "success": bool(headless_result.get("success")),
                        "reasoning": headless_result.get("reasoning"),
                        "sources": headless_result.get("metadata", {}).get("assistant_sources", []),
                    }
                    fallback_result["metadata"]["headless_fallback_reason"] = (
                        "Headless assistant extraction returned no competitors; used article discovery."
                    )
                    result = fallback_result
            else:
                result = self._discover_from_topic(url, num_competitors, user_id)

        logger.info(f"✅ Discovery completed: {result.get('competitor_count', 0)} competitors found")
        return result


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
    discovery = CompetitorDiscovery(ollama_executor=executor)
    
    # Example: Discover competitors from a tech news site
    result = discovery.discover_from_link(
        url="https://www.techcrunch.com",
        num_competitors=5,
        user_id="user_12345"
    )
    
    print("\n" + "="*60)
    print("COMPETITOR DISCOVERY RESULT")
    print("="*60)
    print(f"URL: {result['url']}")
    print(f"Is Competitor Page: {result['is_competitor_page']}")
    print(f"Relevance Score: {result['relevance_score']}/100")
    print(f"Competitors Found: {result['competitor_count']}")
    
    if result['competitors']:
        print("\nCompetitors:")
        for i, comp in enumerate(result['competitors'], 1):
            print(f"  {i}. {comp['name']}")
            print(f"     Description: {comp['description'][:80]}")
            print(f"     Relevance: {comp.get('relevance', 'N/A')}/100")
