"""
RAG core: retrieve + generate + audit log.
Used by ask.py (terminal) and app.py (Streamlit UI).
"""
import csv                                      # audit log writer
import json                                     # to read chunks.json
import os                                       # environment variables, file checks
import re                                       # to strip <think> blocks
from datetime import datetime                   # timestamp for the audit log

# Keep everything local: load the embedding model from the cache without
# contacting Hugging Face (must be set BEFORE importing sentence_transformers)
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

import numpy as np                              # vector maths
import ollama                                   # client for the local Ollama server
from sentence_transformers import SentenceTransformer   # embedding model

LLM = "qwen3.5:4b"                              # Ollama model used for generation
TOP_K = 5                                       # number of chunks sent to the LLM
LOG_FILE = "journal.csv"                        # audit log file

# System prompt (in French, like the source text and the users)
INSTRUCTIONS = """Tu es un assistant pour les analystes Compliance d'une banque suisse.
Reponds UNIQUEMENT a partir des extraits de l'ordonnance OBA-FINMA fournis.
Regles :
- Cite toujours le ou les articles utilises, par exemple (Art. 44).
- Si les extraits traitent du sujet sans y repondre entierement (par exemple ils
  renvoient a une autre loi comme la LBA), donne ce qu'ils disent et signale le renvoi.
- Seulement si AUCUN extrait ne traite du sujet de la question, reponds exactement :
  "Je ne trouve pas la réponse dans l'OBA-FINMA."
- N'invente rien et n'utilise pas tes connaissances generales.
- Reponds en francais, de facon claire et courte."""

embedder = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")   # must match the indexing model
embeddings = np.load("embeddings.npy")          # one normalized vector per chunk
with open("chunks.json", encoding="utf-8") as f:
    chunks = json.load(f)                       # chunk metadata, same order as embeddings


def retrieve(question, top_k=TOP_K):
    """Return the top_k chunks closest to the question (cosine similarity)."""
    q = embedder.encode(question, normalize_embeddings=True)   # embed the question
    scores = embeddings @ q                     # dot product = cosine (vectors are normalized)
    best = np.argsort(scores)[::-1][:top_k]     # indices of the highest scores, best first
    return [(chunks[i], float(scores[i])) for i in best]   # (chunk, score) pairs


def generate(question, passages):
    """Ask the local LLM to answer from the passages, citing the articles."""
    context = "\n\n".join(                      # one block per passage: "[Art. N - title]\ntext"
        f"[{c['article']} - {c['title']}]\n{c['text']}" for c, _ in passages
    )
    messages = [
        {"role": "system", "content": INSTRUCTIONS},   # rules for the model
        {"role": "user", "content": f"Extraits :\n{context}\n\nQuestion : {question}"},   # excerpts + question
    ]
    try:
        # think=False disables the "thinking" mode of models such as Qwen
        response = ollama.chat(model=LLM, messages=messages,
                               options={"temperature": 0}, think=False)
    except (TypeError, ollama.ResponseError):   # older client or model without think support
        response = ollama.chat(model=LLM, messages=messages, options={"temperature": 0})
    answer = response["message"]["content"]     # raw model text
    return re.sub(r"<think>.*?</think>", "", answer, flags=re.S).strip()   # drop any <think> block


def log(question, answer, passages):
    """Audit log: who asked what, when, which answer, which sources."""
    new_file = not os.path.exists(LOG_FILE)     # header needed only for a new file
    # utf-8-sig adds a BOM so Excel opens the accents correctly
    with open(LOG_FILE, "a", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f, delimiter=";")   # ";" separator for French-locale Excel
        if new_file:
            writer.writerow(["date", "utilisateur", "question", "reponse", "sources", "modele"])   # header
        writer.writerow([
            datetime.now().isoformat(timespec="seconds"),   # date and time
            os.getenv("USERNAME", "inconnu"),    # Windows user name
            question,                            # question asked
            answer,                              # answer given
            ", ".join(c["article"] for c, _ in passages),   # source articles
            LLM,                                 # model used
        ])


def ask(question):
    """Full RAG pipeline: retrieve -> generate -> log."""
    passages = retrieve(question)               # find the relevant chunks
    answer = generate(question, passages)       # answer from those chunks
    log(question, answer, passages)             # record it in the audit log
    return answer, passages
