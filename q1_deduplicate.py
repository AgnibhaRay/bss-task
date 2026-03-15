"""
Deduplicate news articles that are essentially the same story repackaged
by different outlets. We check three things: shared tickers, similar titles
(>80%), and published close together (within 2 hours). If all three match,
they're the same story — we keep whichever came first.

We use Union-Find here because duplicates can be transitive: if A matches B
and B matches C, all three should collapse into one group even if A and C
don't directly match. The pairwise comparison is O(n^2), but that's totally
fine for typical news feed sizes.
"""

from difflib import SequenceMatcher
from datetime import datetime, timedelta


# Simple Union-Find so we can group articles that belong to the same story.
class UnionFind:
    def __init__(self, n: int):
        self.parent = list(range(n))
        self.rank = [0] * n

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]  # shortcut to grandparent
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return
        # always attach the shorter tree under the taller one
        if self.rank[ra] < self.rank[rb]:
            ra, rb = rb, ra
        self.parent[rb] = ra
        if self.rank[ra] == self.rank[rb]:
            self.rank[ra] += 1


def _parse_time(value) -> datetime:
    if isinstance(value, datetime):
        return value
    # try a few common timestamp formats we might see in news feeds
    for fmt in ("%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    raise ValueError(f"Unrecognised datetime format: {value}")


# Each check below maps to one of the three duplicate conditions.
# We keep them separate so they're easy to test and tweak independently.

def _shares_ticker(a: dict, b: dict) -> bool:
    """Do these two articles talk about at least one of the same stocks?"""
    return bool(set(a["tickers"]) & set(b["tickers"]))


def _titles_similar(a: dict, b: dict, threshold: float = 0.80) -> bool:
    """Are the headlines basically the same? (>80% similarity)"""
    ratio = SequenceMatcher(None, a["title"].lower(), b["title"].lower()).ratio()
    return ratio > threshold


def _within_time_window(a: dict, b: dict, window: timedelta = timedelta(hours=2)) -> bool:
    """Were they published close enough together to be the same story?"""
    ta = _parse_time(a["published_at"])
    tb = _parse_time(b["published_at"])
    return abs(ta - tb) <= window


def _are_duplicates(a: dict, b: dict) -> bool:
    """All three conditions must hold for us to call it a duplicate."""
    return _shares_ticker(a, b) and _titles_similar(a, b) and _within_time_window(a, b)


def deduplicate_articles(articles: list[dict]) -> list[dict]:
    """
    Takes a list of article dicts (with 'title', 'source', 'published_at',
    'tickers') and removes duplicates. Keeps the earliest article from
    each group of duplicates, and preserves original ordering.
    """
    n = len(articles)
    if n <= 1:
        return list(articles)

    uf = UnionFind(n)

    # compare every pair and merge duplicates into the same group
    for i in range(n):
        for j in range(i + 1, n):
            if _are_duplicates(articles[i], articles[j]):
                uf.union(i, j)

    # collect the groups that union-find built for us
    groups: dict[int, list[int]] = {}
    for i in range(n):
        root = uf.find(i)
        groups.setdefault(root, []).append(i)

    # from each group, pick whichever article was published first
    kept_indices: list[int] = []
    for members in groups.values():
        earliest_idx = min(members, key=lambda i: _parse_time(articles[i]["published_at"]))
        kept_indices.append(earliest_idx)

    # sort so we return them in the same order they came in
    kept_indices.sort()
    return [articles[i] for i in kept_indices]


# quick sanity check
if __name__ == "__main__":
    sample = [
        {
            "title": "Apple beats Q3 earnings expectations",
            "source": "Reuters",
            "published_at": "2025-07-20T10:00:00Z",
            "tickers": ["AAPL"],
        },
        {
            "title": "Apple beats Q3 earnings expectation",  # almost identical headline
            "source": "Bloomberg",
            "published_at": "2025-07-20T11:30:00Z",          # only 1.5h later
            "tickers": ["AAPL"],                              # same ticker -> duplicate
        },
        {
            "title": "Tesla announces new factory in Texas",
            "source": "CNBC",
            "published_at": "2025-07-20T09:00:00Z",
            "tickers": ["TSLA"],                              # different ticker, not a dupe
        },
        {
            "title": "Apple beats Q3 earnings expectations",  # same title but...
            "source": "MarketWatch",
            "published_at": "2025-07-20T14:00:00Z",          # 4 hours later, too far apart
            "tickers": ["AAPL"],
        },
    ]

    result = deduplicate_articles(sample)
    print(f"Input:  {len(sample)} articles")
    print(f"Output: {len(result)} articles\n")
    for a in result:
        print(f"  [{a['source']}] {a['title']}  ({a['published_at']})")
