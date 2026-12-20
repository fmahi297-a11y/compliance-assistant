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
FALLBACK_FR = "Je ne trouve pas la réponse dans l'OBA-FINMA."   # exact "no answer" message (French)
FALLBACK_EN = "I cannot find the answer in the AMLO-FINMA."      # exact "no answer" message (English)
FALLBACKS = (FALLBACK_FR, FALLBACK_EN)

# System prompt (in French, like the source text): the answer is always written in French first
INSTRUCTIONS = """Tu es un assistant pour les analystes Compliance d'une banque suisse.
Reponds UNIQUEMENT a partir des extraits de l'ordonnance OBA-FINMA fournis.
Regles :
- Cite toujours le ou les articles utilises, par exemple (Art. 44).
- Si les extraits traitent du sujet sans y repondre entierement (par exemple ils
  renvoient a une autre loi comme la LBA), donne ce qu'ils disent et signale le renvoi
  en citant l'article de l'autre loi (par exemple art. 2a LBA).
- LBA signifie "loi sur le blanchiment d'argent" (et non loi bancaire). Ne developpe
  pas les autres sigles de lois.
- Seulement si AUCUN extrait ne traite du sujet de la question, reponds exactement :
  "Je ne trouve pas la réponse dans l'OBA-FINMA."
- Cette phrase doit alors etre ta reponse complete : ne l'ajoute jamais a la fin
  d'une reponse partielle.
- N'invente rien et n'utilise pas tes connaissances generales.
- Reponds en francais, de facon claire et courte."""

# Prompt for the second call that translates a French answer for an English question
TRANSLATE = """Translate the following answer from French to English.
- Keep the article citations exactly as they are, for example (Art. 44).
- Write "AMLO-FINMA" for "OBA-FINMA" and "Anti-Money Laundering Act (AMLA)" for "LBA".
- Do not add, remove or explain anything. Output only the translation."""

# common words used to guess the question's language
EN_WORDS = {"what", "when", "who", "how", "why", "where", "which", "is", "are", "the",
            "a", "an", "of", "must", "should", "does", "do", "can", "be", "in"}
FR_WORDS = {"quand", "quel", "quelle", "quels", "quelles", "qui", "comment", "pourquoi",
            "est", "le", "la", "les", "un", "une", "des", "du", "faut", "doit", "que", "qu"}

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


def language(question):
    """Guess the question's language ("fr" or "en") by counting common words."""
    words = set(re.findall(r"[a-zà-ÿ]+", question.lower()))   # lowercase words of the question
    return "en" if len(words & EN_WORDS) > len(words & FR_WORDS) else "fr"   # French by default


def chat(messages):
    """Send messages to the local LLM and return its text, without any <think> block."""
    try:
        # think=False disables the "thinking" mode of models such as Qwen
        # keep_alive keeps the model in memory 30 min (default 5 min) to avoid a slow reload
        response = ollama.chat(model=LLM, messages=messages, options={"temperature": 0},
                               think=False, keep_alive="30m")
    except (TypeError, ollama.ResponseError):   # older client or model without think support
        response = ollama.chat(model=LLM, messages=messages, options={"temperature": 0},
                               keep_alive="30m")
    answer = response["message"]["content"]     # raw model text
    return re.sub(r"<think>.*?</think>", "", answer, flags=re.S).strip()   # drop any <think> block


def generate(question, passages):
    """Answer from the passages, citing the articles, in the question's language."""
    context = "\n\n".join(                      # one block per passage: "[Art. N - title]\ntext"
        f"[{c['article']} - {c['title']}]\n{c['text']}" for c, _ in passages
    )
    messages = [
        {"role": "system", "content": INSTRUCTIONS},   # rules for the model
        {"role": "user", "content": f"Extraits :\n{context}\n\nQuestion : {question}"},   # excerpts + question
    ]
    answer = chat(messages)                     # French answer
    for fallback in FALLBACKS:
        if answer != fallback and fallback in answer:   # fallback glued to a partial answer
            answer = answer.replace(fallback, "").strip()   # keep only the partial answer
    if language(question) == "en":              # English question -> English answer
        if answer == FALLBACK_FR:
            answer = FALLBACK_EN                # fixed sentence, no model call needed
        else:
            answer = chat([{"role": "system", "content": TRANSLATE},
                           {"role": "user", "content": answer}])   # second call: translation
    return answer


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
