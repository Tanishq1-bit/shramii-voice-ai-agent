
from pathlib import Path
from langchain_chroma import Chroma
from fastembed import TextEmbedding

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings

BASE_DIR = Path(__file__).resolve().parent.parent

FAQ_PATH = BASE_DIR / "data" / "faq.txt"
CHROMA_PATH = BASE_DIR / "chroma_db"

class FastEmbed(Embeddings):
    """Local embeddings via fastembed, no API key needed."""

    def __init__(self):
        self.model = TextEmbedding()

    def embed_documents(self, texts):
        return [e.tolist() for e in self.model.embed(texts)]

    def embed_query(self, text):
        return next(iter(self.model.embed([text]))).tolist()

def build_faq_store():

    if not FAQ_PATH.exists():
        raise FileNotFoundError(
            f"FAQ file not found: {FAQ_PATH}"
        )

    with open(FAQ_PATH, encoding="utf-8") as file:
        text = file.read()

    if not text.strip():
        raise ValueError("FAQ file is empty")

    # Split FAQ into question-answer documents
    chunks = [
        chunk.strip()
        for chunk in text.split("Q:")
        if chunk.strip()
    ]

    docs = [
        Document(
            page_content="Q:" + chunk,
            metadata={"source": "faq.txt"}
        )
        for chunk in chunks
    ]

    embeddings = FastEmbed()

    store = Chroma.from_documents(
        documents=docs,
        embedding=embeddings,
        ids=[f"faq-{i}" for i in range(len(docs))],
        persist_directory=str(CHROMA_PATH)
    )
    return store

def answer_question(store, question, threshold=0.8):

    if not question or not question.strip():
        return None

    results = store.similarity_search_with_score(
        question,
        k=1
    )

    if not results:
        return None

    document, distance = results[0]

    # Lower distance means better similarity
    if distance > threshold:
        return None

    return document.page_content