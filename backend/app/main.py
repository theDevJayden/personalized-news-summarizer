from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import aiosqlite

from .database import init_db, get_db
from .ingestion import ingest_all_feeds
from .nlp import extract_knowledge

app = FastAPI(title="Personalized News Summarizer API")

# Enable CORS for cross-domain requests
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allows requests from any domain (e.g. Streamlit Cloud)
    allow_credentials=True,
    allow_methods=["*"],  # Allows GET, POST, PUT, DELETE, etc.
    allow_headers=["*"],  # Allows all HTTP headers
)

@app.on_event("startup")
async def on_startup():
    await init_db()

@app.get("/")
async def root():
    return {"message": "News Summarizer API is running!"}

@app.post("/api/feeds")
async def add_feed(name: str, url: str, db: aiosqlite.Connection = Depends(get_db)):
    try:
        cursor = await db.execute(
            "INSERT INTO feeds (name, url) VALUES (?, ?)",
            (name, url)
        )
        await db.commit()
        return {"id": cursor.lastrowid, "name": name, "url": url}
    except aiosqlite.IntegrityError:
        raise HTTPException(status_code=400, detail="Feed URL already exists.")

@app.post("/api/ingest")
async def trigger_ingest(db: aiosqlite.Connection = Depends(get_db)):
    count = await ingest_all_feeds(db)
    return {"status": "success", "articles_ingested": count}

@app.post("/api/process")
async def process_articles(db: aiosqlite.Connection = Depends(get_db)):
    """
    Reads unprocessed articles, executes local AI extraction, and stores Entities & Triples.
    """
    async with db.execute("SELECT id, title, summary FROM articles WHERE processed = 0") as cursor:
        articles = await cursor.fetchall()

    processed_count = 0
    for article in articles:
        article_id = article["id"]
        full_text = f"{article['title']}. {article['summary'] or ''}"
        
        # Run spaCy extraction logic
        knowledge = extract_knowledge(full_text)
        
        # Save extracted Entities
        for ent in knowledge["entities"]:
            await db.execute(
                "INSERT INTO entities (article_id, name, type) VALUES (?, ?, ?)",
                (article_id, ent["name"], ent["type"])
            )
            
        # Save extracted Triples
        for triple in knowledge["triples"]:
            await db.execute(
                "INSERT INTO triples (article_id, subject, predicate, object) VALUES (?, ?, ?, ?)",
                (article_id, triple["subject"], triple["predicate"], triple["object"])
            )

        # Mark as processed
        await db.execute("UPDATE articles SET processed = 1 WHERE id = ?", (article_id,))
        processed_count += 1

    await db.commit()
    return {"status": "success", "articles_processed": processed_count}

@app.get("/api/articles")
async def get_articles(db: aiosqlite.Connection = Depends(get_db)):
    async with db.execute("SELECT * FROM articles ORDER BY id DESC") as cursor:
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]

@app.get("/api/graph")
async def get_graph(db: aiosqlite.Connection = Depends(get_db)):
    """
    Returns extracted entities and triples for graph visualization.
    """
    async with db.execute("SELECT * FROM entities") as e_cursor:
        entities = [dict(r) for r in await e_cursor.fetchall()]
        
    async with db.execute("SELECT * FROM triples") as t_cursor:
        triples = [dict(r) for r in await t_cursor.fetchall()]

    return {"entities": entities, "triples": triples}                                                                                      