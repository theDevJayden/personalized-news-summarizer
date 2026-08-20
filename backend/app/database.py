from pathlib import Path
import aiosqlite

BASE_DIR = Path(__file__).resolve().parent.parent.parent
DB_PATH = BASE_DIR / "news_graph.db"

DEFAULT_FEEDS = [
    ("BBC News", "http://feeds.bbci.co.uk/news/rss.xml"),
    ("BBC World", "http://feeds.bbci.co.uk/news/world/rss.xml"),
    ("BBC Tech", "http://feeds.bbci.co.uk/news/technology/rss.xml"),
]


async def connect_db():
    """Returns a direct active database connection with row_factory configured."""
    db = await aiosqlite.connect(DB_PATH)
    db.row_factory = aiosqlite.Row
    return db


async def init_db():
    """Initializes schema and seeds default RSS feeds if the database is empty."""
    async with await connect_db() as db:
        # 1. Feeds table
        await db.execute("""
            CREATE TABLE IF NOT EXISTS feeds (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                url TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                last_fetched TIMESTAMP
            )
        """)

        # 2. Raw Articles table
        await db.execute("""
            CREATE TABLE IF NOT EXISTS articles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                feed_id INTEGER NOT NULL,
                guid TEXT UNIQUE NOT NULL,
                title TEXT NOT NULL,
                link TEXT NOT NULL,
                summary TEXT,
                published_at TEXT,
                processed BOOLEAN DEFAULT 0,
                FOREIGN KEY (feed_id) REFERENCES feeds (id)
            )
        """)

        # 3. Knowledge Graph Nodes (Entities)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS entities (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                article_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                type TEXT NOT NULL,
                FOREIGN KEY (article_id) REFERENCES articles (id)
            )
        """)

        # 4. Knowledge Graph Edges (Triples)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS triples (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                article_id INTEGER NOT NULL,
                subject TEXT NOT NULL,
                predicate TEXT NOT NULL,
                object TEXT NOT NULL,
                FOREIGN KEY (article_id) REFERENCES articles (id)
            )
        """)

        # 5. Seed default feeds if feeds table is empty
        async with db.execute("SELECT COUNT(*) FROM feeds") as cursor:
            row = await cursor.fetchone()
            count = row[0] if row else 0

        if count == 0:
            for name, url in DEFAULT_FEEDS:
                try:
                    await db.execute(
                        "INSERT OR IGNORE INTO feeds (name, url) VALUES (?, ?)",
                        (name, url),
                    )
                except Exception as e:
                    print(f"Error seeding feed {name}: {e}")

        await db.commit()


async def get_db():
    """FastAPI dependency yielding a database connection per request."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        yield db