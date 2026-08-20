import logging
import aiosqlite
import feedparser
import httpx

logger = logging.getLogger("uvicorn.error")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}


async def fetch_rss_feed(url: str):
    """Downloads an RSS feed asynchronously with browser headers and status checks."""
    async with httpx.AsyncClient(follow_redirects=True, timeout=15.0, headers=HEADERS) as client:
        response = await client.get(url)
        response.raise_for_status()
        feed = feedparser.parse(response.text)
        return feed.entries


async def ingest_all_feeds(db: aiosqlite.Connection) -> int:
    """Fetches articles from registered feeds in SQLite and saves new articles."""
    async with db.execute("SELECT id, url FROM feeds") as cursor:
        feeds = await cursor.fetchall()

    if not feeds:
        logger.warning("No RSS feeds registered in database during ingestion.")
        return 0

    total_new_articles = 0

    for feed in feeds:
        feed_id = feed["id"]
        feed_url = feed["url"]

        try:
            entries = await fetch_rss_feed(feed_url)
            for entry in entries:
                # Robust fallback for GUID (id -> link -> title)
                guid = getattr(entry, "id", None) or getattr(entry, "link", None) or getattr(entry, "title", None)
                if not guid:
                    continue

                title = getattr(entry, "title", "No Title")
                link = getattr(entry, "link", "")
                summary = getattr(entry, "summary", "")
                published_at = getattr(entry, "published", "")

                try:
                    cursor = await db.execute(
                        """
                        INSERT OR IGNORE INTO articles (feed_id, guid, title, link, summary, published_at)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (feed_id, str(guid), str(title), str(link), str(summary), str(published_at)),
                    )
                    if cursor.rowcount > 0:
                        total_new_articles += 1
                except aiosqlite.IntegrityError:
                    # Duplicate GUID already in DB, skip
                    continue

        except Exception as e:
            logger.error(f"Error fetching feed {feed_url}: {e}")

    await db.commit()
    return total_new_articles