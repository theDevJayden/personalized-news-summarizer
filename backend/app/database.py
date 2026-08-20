from pathlib import Path
import aiosqlite

BASE_DIR = Path(__file__).resolve().parent.parent.parent
DB_PATH = BASE_DIR / "news_graph.db"

DEFAULT_FEEDS = [
    ("BBC News", "http://feeds.bbci.co.uk/news/rss.xml"),
    ("BBC Tech", "http://feeds.bbci.co.uk/news/technology/rss.xml"),
    ("BBC World", "http://feeds.bbci.co.uk/news/world/rss.xml"),
]


async def connect_db() -> aiosqlite.Connection:
    """Creates a database connection with WAL mode and busy timeout configured."""
    db = await aiosqlite.connect(DB_PATH)
    db.row_factory = aiosqlite.Row
    await db.execute("PRAGMA journal_mode=WAL;")
    await db.execute("PRAGMA busy_timeout=5000;")
    return db


async def init_db():
    """Initializes database schema and seeds default feeds if empty."""
    db = await connect_db()
    try:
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
                await db.execute(
                    "INSERT OR IGNORE INTO feeds (name, url) VALUES (?, ?)",
                    (name, url),
                )

        await db.commit()
    finally:
        await db.close()


async def get_db():
    """FastAPI dependency yielding a PRAGMA-configured database connection."""
    db = await connect_db()
    try:
        yield db
    finally:
        await db.close()