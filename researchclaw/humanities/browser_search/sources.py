"""Browser-search source definitions."""

from __future__ import annotations

from urllib.parse import quote_plus


SOURCE_SEARCH_URLS: dict[str, str] = {
    "google_scholar": "https://scholar.google.com/scholar?q={query}",
    "cnki": "https://kns.cnki.net/kns8s/defaultresult/index?kw={query}",
    "wanfang": "https://s.wanfangdata.com.cn/paper?q={query}",
    "cqvip": "https://www.cqvip.com/search?k={query}",
    "jstor": "https://www.jstor.org/action/doBasicSearch?Query={query}",
    "project_muse": "https://muse.jhu.edu/search?action=search&query={query}",
}


def build_search_tasks(topic: str, sources: tuple[str, ...], max_results: int) -> list[dict[str, object]]:
    query = quote_plus(topic)
    tasks: list[dict[str, object]] = []
    for source in sources:
        template = SOURCE_SEARCH_URLS.get(source)
        if not template:
            continue
        tasks.append(
            {
                "source": source,
                "url": template.format(query=query),
                "query": topic,
                "max_results": max_results,
                "expected_export": "jsonl records with title, authors, year, venue, url, abstract, cite_key",
            }
        )
    return tasks
