import feedparser
import httpx
import aiosqlite

async def fetch_rss_feed(url: str):
    """
    Downloads an RSS feed asynchronously and parses its XML contents.
    """
    async with httpx.AsyncClient(follow_redirects=True) as client:
        response = await client.get(url)
        feed = feedparser.parse(response.text)
        return feed.entries

async def ingest_all_feeds(db: aiosqlite.Connection) -> int:
    """
    Fetches articles from all registered feeds in SQLite and saves new articles.
    """
    async with db.execute("SELECT id, url FROM feeds") as cursor:
        feeds = await cursor.fetchall()

    total_new_articles = 0

    for feed in feeds:
        feed_id = feed["id"]
        feed_url = feed["url"]

        try:
            entries = await fetch_rss_feed(feed_url)
            for entry in entries:
                guid = getattr(entry, "id", entry.link)
                title = getattr(entry, "title", "No Title")
                link = getattr(entry, "link", "")
                summary = getattr(entry, "summary", "")
                published_at = getattr(entry, "published", "")

                try:
                    await db.execute(
                        """
                        INSERT INTO articles (feed_id, guid, title, link, summary, published_at)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (feed_id, guid, title, link, summary, published_at)
                    )
                    total_new_articles += 1
                except aiosqlite.IntegrityError:
                    # Article already exists in DB (duplicate GUID), skip it
                    continue

        except Exception as e:
            print(f"Error fetching feed {feed_url}: {e}")

    await db.commit()
    return total_new_articles