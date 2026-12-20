"""Retrieval only: ask a question and print the 3 closest chunks."""
import json                                     # to read chunks.json

import numpy as np                              # vector maths
from sentence_transformers import SentenceTransformer   # embedding model

model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")   # must match the indexing model
embeddings = np.load("embeddings.npy")          # one normalized vector per chunk
with open("chunks.json", encoding="utf-8") as f:
    chunks = json.load(f)                       # chunk metadata, same order as embeddings

while True:                                     # interactive loop
    question = input("\nVotre question (Entree pour quitter) : ").strip()   # read a question
    if not question:                            # empty line -> quit
        break
    q = model.encode(question, normalize_embeddings=True)   # embed the question
    scores = embeddings @ q                     # cosine similarity (vectors are normalized)
    best = np.argsort(scores)[::-1][:3]         # indices of the 3 highest scores
    for rank, i in enumerate(best, 1):          # print each result, ranked from 1
        c = chunks[i]                           # the matching chunk
        print(f"\n{rank}. {c['article']} {c['title']}  (score {scores[i]:.2f})")   # header line
        print("   " + c["text"][:300] + "...")  # first 300 characters of the chunk text
