"""SHALINI Brain V1 — Internet Research Engine.
Performs search query generation, web page retrieval, content extraction,
evidence ranking, and persistent source caching.
"""

from typing import List, Dict, Any, Optional
import hashlib
import time
import re
import urllib.parse

try:
    import httpx
except ImportError:
    httpx = None


class InternetResearchEngine:
    """Modular, safe research engine for investigating technical topics."""

    def __init__(self, cache_store: Optional[Dict[str, Any]] = None):
        self._cache = cache_store if cache_store is not None else {}

    def generate_search_queries(self, topic: str) -> List[str]:
        """Generate targeted keyword queries for technical research."""
        clean_topic = topic.strip()
        queries = [clean_topic]
        
        words = clean_topic.split()
        if len(words) > 2:
            queries.append(" ".join(words[:4]) + " documentation")
            queries.append(" ".join(words[:4]) + " official guide")
        else:
            queries.append(f"{clean_topic} docs")
            queries.append(f"{clean_topic} python")
            
        return list(dict.fromkeys(queries))[:3]

    def fetch_url_text(self, url: str, timeout: float = 8.0) -> Dict[str, Any]:
        """Fetch and extract clean text from a web page."""
        cache_key = hashlib.sha256(url.encode()).hexdigest()
        if cache_key in self._cache:
            return self._cache[cache_key]

        if not httpx:
            return {"url": url, "error": "httpx not installed", "text": "", "status": "FAILED"}

        try:
            headers = {"User-Agent": "SHALINI-ResearchEngine/1.0 (Windows NT 10.0; Win64; x64)"}
            with httpx.Client(timeout=timeout, follow_redirects=True) as client:
                resp = client.get(url, headers=headers)
                if resp.status_code == 200:
                    text = self._extract_clean_text(resp.text)
                    result = {
                        "url": url,
                        "status": "SUCCESS",
                        "status_code": 200,
                        "text": text[:3000],  # Bounded excerpt to preserve memory
                        "content_hash": hashlib.sha256(text.encode()).hexdigest(),
                        "timestamp": time.time(),
                    }
                    self._cache[cache_key] = result
                    return result
                return {"url": url, "status": "FAILED", "status_code": resp.status_code, "text": ""}
        except Exception as e:
            return {"url": url, "status": "ERROR", "error": str(e), "text": ""}

    def _extract_clean_text(self, html: str) -> str:
        """Strip HTML tags, scripts, and styles cleanly."""
        # Remove script and style elements
        clean = re.sub(r"(?is)<(script|style).*?>.*?</\1>", "", html)
        # Remove tags
        clean = re.sub(r"<[^>]+>", " ", clean)
        # Normalize whitespace
        clean = re.sub(r"\s+", " ", clean).strip()
        return clean

    def rank_evidence(self, query: str, documents: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Rank retrieved research documents by relevance score."""
        q_tokens = set(query.lower().split())
        scored = []
        for doc in documents:
            text = doc.get("text", "").lower()
            score = sum(1 for tok in q_tokens if tok in text)
            scored.append((score, doc))
        
        scored.sort(key=lambda x: x[0], reverse=True)
        return [doc for _, doc in scored]
