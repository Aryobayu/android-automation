"""
Research Engine - Real-time web intelligence via Chrome and Termux.
"""
from __future__ import annotations

import asyncio
import time
import json
from typing import Dict, Any, List, Optional
from dataclasses import dataclass
from urllib.parse import urljoin, urlparse

from shared.protocol import QueryPayload, ResearchResultPayload
from agent.adapters.base import Adapter
from agent.browser import BrowserBridge


@dataclass
class ResearchConfig:
    max_concurrent: int = 3
    request_timeout: int = 30
    max_depth: int = 2
    user_agent: str = "Mozilla/5.0 (Linux; Android 13; Redmi 10C) AppleWebKit/537.36"


class ResearchEngine:
    """Main research engine coordinating Chrome and Termux executors."""

    def __init__(self, config, adapters):
        self.config = config
        self.adapters = adapters
        self.research_config = ResearchConfig()
        self.browser = BrowserBridge(config, adapters)
        self._semaphore = asyncio.Semaphore(self.research_config.max_concurrent)

    async def execute(self, query: QueryPayload) -> Dict[str, Any]:
        """Execute a research query."""
        start_time = time.time()

        try:
            # Plan the research
            plan = await self._plan_research(query)

            # Execute based on mode
            if query.mode == "chrome" or (query.mode == "auto" and self._needs_browser(query.query)):
                results = await self._execute_chrome_research(plan, query)
            else:
                results = await self._execute_termux_research(plan, query)

            # Extract and validate
            extracted = await self._extract_data(results, query.extract_schema)
            validated = await self._validate_findings(extracted, results)

            # Generate summary
            summary = await self._generate_summary(query.query, validated)

            confidence = self._calculate_confidence(validated, results)

            exec_time = (time.time() - start_time) * 1000

            return ResearchResultPayload(
                query=query.query,
                summary=summary,
                sources=results.get("sources", []),
                extracted_data=validated,
                confidence=confidence,
                execution_time_ms=exec_time,
            ).to_dict()

        except Exception as e:
            return ResearchResultPayload(
                query=query.query,
                summary=f"Research failed: {str(e)}",
                sources=[],
                extracted_data={},
                confidence=0.0,
                execution_time_ms=(time.time() - start_time) * 1000,
            ).to_dict()

    def _needs_browser(self, query: str) -> bool:
        """Determine if query needs browser (JS-heavy, dynamic content)."""
        browser_keywords = ["javascript", "dynamic", "react", "vue", "angular", "spa", "ajax", "infinite scroll"]
        return any(kw in query.lower() for kw in browser_keywords)

    async def _plan_research(self, query: QueryPayload) -> Dict[str, Any]:
        """Plan research strategy - decompose query into sub-queries."""
        # Simple planning - in production, use LLM
        sub_queries = [query.query]

        # Add variations for better coverage
        if "price" in query.query.lower() or "cost" in query.query.lower():
            sub_queries.extend([
                f"{query.query} site:amazon.com",
                f"{query.query} site:ebay.com",
                f"{query.query} harga",
            ])
        elif "spec" in query.query.lower() or "specification" in query.query.lower():
            sub_queries.extend([
                f"{query.query} site:gsmarena.com",
                f"{query.query} site:kimovil.com",
            ])
        elif "review" in query.query.lower():
            sub_queries.extend([
                f"{query.query} site:reddit.com",
                f"{query.query} site:youtube.com",
            ])

        return {
            "original_query": query.query,
            "sub_queries": sub_queries[:query.max_sources],
            "depth": query.depth,
            "extract_schema": query.extract_schema,
        }

    async def _execute_chrome_research(self, plan: Dict, query: QueryPayload) -> Dict[str, Any]:
        """Execute research using Chrome CDP."""
        results = {"sources": [], "pages": []}

        async with self._semaphore:
            for sub_query in plan["sub_queries"]:
                try:
                    # Search via Google/Bing
                    search_url = f"https://www.google.com/search?q={sub_query.replace(' ', '+')}"
                    page_result = await self.browser.navigate_and_extract(search_url, wait_for="body")

                    if page_result.get("success"):
                        # Extract links from search results
                        links = await self._extract_search_links(page_result)
                        results["pages"].append({
                            "query": sub_query,
                            "url": search_url,
                            "content": page_result.get("content", ""),
                            "links": links[:5],  # Top 5 results
                        })

                        # Visit top links
                        for link in links[:3]:
                            try:
                                detail = await self.browser.navigate_and_extract(link, wait_for="body")
                                if detail.get("success"):
                                    results["sources"].append({
                                        "url": link,
                                        "title": detail.get("title", ""),
                                        "content": detail.get("content", "")[:5000],
                                        "query": sub_query,
                                    })
                            except Exception:
                                pass

                except Exception as e:
                    print(f"Chrome research error for {sub_query}: {e}")

        return results

    async def _execute_termux_research(self, plan: Dict, query: QueryPayload) -> Dict[str, Any]:
        """Execute research using Termux (httpx/playwright)."""
        results = {"sources": [], "pages": []}
        termux = self.adapters["termux"]

        async with self._semaphore:
            for sub_query in plan["sub_queries"]:
                try:
                    # Use httpx via Python script
                    script = f"""
import asyncio
import httpx
from bs4 import BeautifulSoup
import urllib.parse

async def search(query):
    url = f"https://html.duckduckgo.com/html/?q={urllib.parse.quote(query)}"
    async with httpx.AsyncClient(timeout=30, headers={{"User-Agent": "{self.research_config.user_agent}"}}) as client:
        resp = await client.get(url)
        soup = BeautifulSoup(resp.text, 'html.parser')
        results = []
        for link in soup.select('.result__url, .result__snippet'):
            results.append(link.get_text(strip=True))
        return results[:10]

print(asyncio.run(search({json.dumps(sub_query)})))
"""
                    result = await termux.execute("python", {"code": script})
                    if result.success:
                        results["pages"].append({
                            "query": sub_query,
                            "content": result.data,
                        })

                except Exception as e:
                    print(f"Termux research error for {sub_query}: {e}")

        return results

    async def _extract_search_links(self, page_result: Dict) -> List[str]:
        """Extract result links from search page."""
        # This would use CDP to query DOM for result links
        links = []
        content = page_result.get("content", "")
        # Simple extraction - in production, use proper DOM querying
        import re
        for match in re.finditer(r'href="(https?://[^"]+)"', content):
            url = match.group(1)
            if not any(bad in url for bad in ["google.com/search", "google.com/url", "webcache"]):
                links.append(url)
        return list(dict.fromkeys(links))[:10]  # Deduplicate

    async def _extract_data(self, results: Dict, schema: Optional[Dict]) -> Dict[str, Any]:
        """Extract structured data from results."""
        if not schema:
            # Default extraction
            return {
                "urls": [s["url"] for s in results.get("sources", [])],
                "titles": [s.get("title", "") for s in results.get("sources", [])],
                "snippets": [s.get("content", "")[:200] for s in results.get("sources", [])],
            }

        # Schema-guided extraction would go here
        # For now, return raw
        return {"raw_sources": results.get("sources", [])}

    async def _validate_findings(self, extracted: Dict, results: Dict) -> Dict[str, Any]:
        """Cross-validate findings across sources."""
        validated = extracted.copy()
        validated["validation"] = {
            "source_count": len(results.get("sources", [])),
            "unique_domains": len(set(urlparse(s["url"]).netloc for s in results.get("sources", []))),
            "consensus_score": 0.8,  # Placeholder
        }
        return validated

    async def _generate_summary(self, query: str, validated: Dict) -> str:
        """Generate human-readable summary."""
        sources = validated.get("raw_sources", [])
        if not sources:
            return f"No results found for: {query}"

        top_source = sources[0] if sources else {}
        return f"Found {len(sources)} sources for '{query}'. Top result: {top_source.get('title', 'Unknown')} - {top_source.get('url', '')}"

    def _calculate_confidence(self, validated: Dict, results: Dict) -> float:
        """Calculate confidence score."""
        val = validated.get("validation", {})
        source_count = val.get("source_count", 0)
        unique_domains = val.get("unique_domains", 0)

        # Simple heuristic
        confidence = min(0.9, 0.3 + (source_count * 0.05) + (unique_domains * 0.1))
        return round(confidence, 2)