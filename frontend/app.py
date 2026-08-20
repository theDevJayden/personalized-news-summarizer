import os
import sys
import threading
import time
import pandas as pd
from pyvis.network import Network
import requests
import streamlit as st
import streamlit.components.v1 as components
import uvicorn

# 1. Add the project root folder to Python's search path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))


# 2. Function to launch FastAPI in a background thread
def start_backend():
    uvicorn.run("backend.app.main:app", host="127.0.0.1", port=8000, log_level="error")


# 3. Start FastAPI once when Streamlit launches
if "BACKEND_STARTED" not in os.environ:
    os.environ["BACKEND_STARTED"] = "true"
    thread = threading.Thread(target=start_backend, daemon=True)
    thread.start()
    time.sleep(2)  # Give FastAPI 2 seconds to initialize

API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000/api")

st.set_page_config(page_title="AI News Knowledge Graph & Summarizer", layout="wide")

st.title("📰 AI News Knowledge Graph & Summarizer")
st.write("Extracting Summaries, Entities & Triples from Live News Feeds")

# Sidebar Controls
st.sidebar.header("Pipeline Controls")

if st.sidebar.button("1. Fetch New Articles"):
    with st.spinner("Ingesting fresh feeds..."):
        try:
            res = requests.post(f"{API_BASE_URL}/ingest")
            if res.status_code == 200:
                count = res.json().get("articles_ingested", 0)
                st.sidebar.success(f"Ingested {count} new articles!")
                time.sleep(1)
                st.rerun()  # Force page refresh to load newly fetched articles
            else:
                st.sidebar.error(f"Failed to fetch feeds (Status: {res.status_code}).")
        except Exception as e:
            st.sidebar.error(f"Connection Error: {e}")

if st.sidebar.button("2. Process with AI (NLP)"):
    with st.spinner("Extracting entities & triples..."):
        try:
            res = requests.post(f"{API_BASE_URL}/process")
            if res.status_code == 200:
                count = res.json().get("articles_processed", 0)
                st.sidebar.success(f"Processed {count} articles!")
                time.sleep(1)
                st.rerun()  # Force page refresh to load graph data
            else:
                st.sidebar.error(f"Failed to process articles (Status: {res.status_code}).")
        except Exception as e:
            st.sidebar.error(f"Connection Error: {e}")

# Fetch Data from API
try:
    graph_res = requests.get(f"{API_BASE_URL}/graph")
    graph_data = (
        graph_res.json()
        if graph_res.status_code == 200
        else {"entities": [], "triples": []}
    )
except Exception:
    graph_data = {"entities": [], "triples": []}

try:
    articles_res = requests.get(f"{API_BASE_URL}/articles")
    articles = articles_res.json() if articles_res.status_code == 200 else []
except Exception:
    articles = []

entities = graph_data.get("entities", [])
triples = graph_data.get("triples", [])

# Main Navigation Tabs
tab1, tab2, tab3 = st.tabs(["📝 Article Summaries", "🌐 Knowledge Graph", "📊 Raw Data"])

# --- TAB 1: ARTICLE SUMMARIES & ENTITY SEARCH ---
with tab1:
    st.subheader("Latest News Summaries")

    # Entity Filter / Search Bar
    if entities:
        unique_entity_names = sorted(list(set(e["name"] for e in entities)))
        selected_entity = st.selectbox(
            "🔍 Filter articles by Entity (Person, Location, Org):",
            ["All Entities"] + unique_entity_names,
        )
    else:
        selected_entity = "All Entities"

    st.markdown("---")

    if not articles:
        st.info("No articles found in the database. Click 'Fetch New Articles' in the sidebar!")
    else:
        displayed_count = 0
        for art in articles:
            title = art.get("title", "No Title")
            summary = art.get("summary", "No summary available.")
            link = art.get("link", "#")
            published = art.get("published_at", "N/A")

            # Check entity filter match
            if selected_entity != "All Entities":
                full_text = f"{title} {summary}".lower()
                if selected_entity.lower() not in full_text:
                    continue

            displayed_count += 1

            # Render Article Card
            with st.container():
                st.markdown(f"### [{title}]({link})")
                st.caption(f"📅 Published: {published}")
                st.write(f"**Summary / Excerpt:** {summary}")
                st.markdown("---")

        if displayed_count == 0:
            st.warning(f"No articles found mentioning '{selected_entity}'.")

# --- TAB 2: INTERACTIVE KNOWLEDGE GRAPH ---
with tab2:
    st.subheader("Interactive Entity Relationship Graph")

    if not triples and not entities:
        st.info("No knowledge graph data yet. Process feeds to view the network graph!")
    else:
        net = Network(
            height="650px",
            width="100%",
            bgcolor="#1e1e1e",
            font_color="white",
            directed=True,
        )
        added_nodes = set()

        for ent in entities:
            name = ent["name"]
            if name not in added_nodes:
                net.add_node(name, label=name, title=f"Type: {ent['type']}", size=18)
                added_nodes.add(name)

        for t in triples:
            subj = t["subject"]
            obj = t["object"]
            pred = t["predicate"]

            if subj not in added_nodes:
                net.add_node(subj, label=subj, size=14)
                added_nodes.add(subj)

            if obj not in added_nodes:
                net.add_node(obj, label=obj, size=14)
                added_nodes.add(obj)

            net.add_edge(
                subj,
                obj,
                title=pred,
                label=pred,
                color="#00adb5",
                font={"color": "#00adb5", "size": 10},
            )

        net.barnes_hut(gravity=-3000, central_gravity=0.3, spring_length=150)

        html_path = "graph.html"
        net.save_graph(html_path)

        with open(html_path, "r", encoding="utf-8") as f:
            html_content = f.read()

        components.html(html_content, height=670)

# --- TAB 3: RAW DATA ---
with tab3:
    st.subheader("📊 Extracted Data Overview")

    col1, col2 = st.columns(2)
    with col1:
        st.write("### Extracted Entities")
        if entities:
            df_entities = pd.DataFrame(entities)[["name", "type"]].drop_duplicates()
            st.dataframe(df_entities, use_container_width=True)
        else:
            st.info("No entities found. Click 'Process with AI (NLP)' in the sidebar!")

    with col2:
        st.write("### Extracted Triples (SVO)")
        if triples:
            df_triples = pd.DataFrame(triples)[["subject", "predicate", "object"]].drop_duplicates()
            st.dataframe(df_triples, use_container_width=True)
        else:
            st.info("No triples found. Click 'Process with AI (NLP)' in the sidebar!")

    st.markdown("---")
    st.write("### 📰 Ingested Articles")
    if articles:
        df_articles = pd.DataFrame(articles)
        cols_to_show = [
            c
            for c in ["id", "title", "published_at", "processed", "link"]
            if c in df_articles.columns
        ]
        st.dataframe(df_articles[cols_to_show], use_container_width=True)
    else:
        st.info("No articles found. Click 'Fetch New Articles' in the sidebar!")