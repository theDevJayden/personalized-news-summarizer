import feedparser
import httpx
import aiosqlite

# Default RSS feeds to use if the database table is empty
DEFAULT_FEEDS = [
    ("BBC News", "http://feeds.bbci.co.uk/news/rss.xml"),
    ("BBC World", "http://feeds.bbci.co.uk/news/world/rss.xml"),
    ("BBC Tech", "http://feeds.bbci.co.uk/news/technology/rss.xml"),
]

async def fetch_rss_feed(url: str):
    """
    Downloads an RSS feed asynchronously and parses its XML contents.
    """
    async with httpx.AsyncClient(follow_redirects=True) as client:
        response = await client.get(url)
        feed = feedparser.parse(response.text)
        return feed.entries

async def seed_feeds_if_empty(db: aiosqlite.Connection):
    """
    Inserts default RSS feeds into the database if the 'feeds' table is empty.
    """
    async with db.execute("SELECT COUNT(*) FROM feeds") as cursor:
        row = await cursor.fetchone()
        count = row[0] if row else 0

    if count == 0:
        for name, url in DEFAULT_FEEDS:
            try:
                await db.execute(
                    "INSERT INTO feeds (name, url) VALUES (?, ?)",
                    (name, url)
                )
            except Exception as e:
                print(f"Error seeding feed {name}: {e}")
        await db.commit()

async def ingest_all_feeds(db: aiosqlite.Connection) -> int:
    """
    Fetches articles from all registered feeds in SQLite and saves new articles.
    """
    # 1. Make sure default feeds exist in the database
    await seed_feeds_if_empty(db)

    # 2. Fetch the feeds from the database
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