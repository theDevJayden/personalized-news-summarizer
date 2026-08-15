from pathlib import Path
import aiosqlite

BASE_DIR = Path(__file__).resolve().parent.parent.parent
DB_PATH = BASE_DIR / "news_graph.db"


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        # Feeds table
        await db.execute("""
            CREATE TABLE IF NOT EXISTS feeds (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                url TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                last_fetched TIMESTAMP
            )
        """)
        
        # Raw Articles table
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

        # Knowledge Graph Nodes (Entities)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS entities (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                article_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                type TEXT NOT NULL,
                FOREIGN KEY (article_id) REFERENCES articles (id)
            )
        """)

        # Knowledge Graph Edges (Triples: Subject -> Predicate -> Object)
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

        await db.commit()

async def get_db():
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        yield db