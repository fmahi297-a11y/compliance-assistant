"""
Offline indexing: split the OBA-FINMA article by article, compute the embeddings
and save the search index (chunks.json + embeddings.npy).
"""
import json                                     # to write chunks.json
import re                                       # text cleaning and splitting

import numpy as np                              # to save the embeddings
from pypdf import PdfReader                     # PDF text extraction
from sentence_transformers import SentenceTransformer   # embedding model

PDF = "oba_finma.pdf"                           # source document
MODEL = "paraphrase-multilingual-MiniLM-L12-v2" # embedding model (must match rag.py and search.py)
MAX_WORDS = 100                                 # the model reads ~128 tokens max: long articles are split
OVERLAP = 20                                    # words shared by two consecutive chunks of an article

# 1. Read all pages
reader = PdfReader(PDF)                         # open the PDF
lines = []                                      # all text lines of the document
for page in reader.pages:
    lines.extend((page.extract_text() or "").splitlines())   # empty string if a page has no text

# 2. Clean: remove running headers, page numbers, footnotes, chapter headings
noise = [
    r"^O de la FINMA sur le blanchiment",       # running header
    r"^Blanchiment d.argent\s*$",               # running header
    r"^\d+\s*/\s*\d+\s*$",                      # page number "3 / 42"
    r"^955\.033\.0\s*$",                        # RS number
    r"^\d+\s+(RS|RO|FF|Nouvelle|Introduit|Abrog|Rectifi|Erratum|Voir|En vigueur)",  # footnotes
    r"^(Chapitre|Section|Titre)\s+\w+",         # structure headings
    r".*\(RO \d{4}",                            # footnote continuation "(RO 2020 5327)"
]
clean = [l.strip() for l in lines               # keep stripped lines that are non-empty
         if l.strip() and not any(re.match(p, l.strip()) for p in noise)]   # and match no noise pattern
text = "\n".join(clean)                         # back to a single string
# rejoin words hyphenated at line end "blanchi-\nment" -> "blanchiment"
# (the hyphen is followed by a newline, not a space; only rejoin when the next
#  part starts with a lowercase letter, to keep "Etats-\nUnis")
text = re.sub(r"(\w)-\n([a-zà-ÿ])", r"\1\2", text)

# 3. Split article by article ("Art. 3", "Art. 12a", ...)
parts = re.split(r"\n(?=Art\.\s*\d+[a-z]*\s)", text)   # split before each line starting with "Art. N"
# Article numbers have 1 or 2 digits: "Art. 3541" = article 35 + footnote 41
articles = []                                   # parsed articles
for p in parts:
    m = re.match(r"Art\.\s*(\d{1,2}[a-z]?)(\d*)\s+(.*)", p)   # group 1 = article number, group 2 = footnote
    if not m:
        continue                                # text before article 1 (title, preamble)
    if re.match(r"Art\.\s*\d+[a-z]?\s+à\s", p):
        continue                                # "Art. 30 à 34": group of repealed articles, no content
    first_line, _, body = p.partition("\n")     # first line = "Art. N Title", rest = body
    articles.append({
        "article": f"Art. {m.group(1)}",        # e.g. "Art. 35" (footnote digits dropped)
        "title": re.sub(r"^Art\.\s*\d+[a-z]?\s*", "", first_line).strip(),   # title without "Art. N"
        "text": " ".join(body.split()),         # body flattened to single spaces
    })
print(f"{len(articles)} articles trouves")      # progress message

# 4. Split long articles into overlapping chunks
chunks = []                                     # final list of chunks
for a in articles:
    words = a["text"].split()                   # article body as words
    step = MAX_WORDS - OVERLAP                  # window start moves by 80 words
    for start in range(0, max(len(words), 1), step):   # at least one chunk, even for an empty body
        piece = " ".join(words[start:start + MAX_WORDS])   # window of up to MAX_WORDS words
        chunks.append({
            "article": a["article"],            # each chunk keeps its article number
            "title": a["title"],                # and its title
            "text": piece,
        })
        if start + MAX_WORDS >= len(words):     # the window reached the end of the article
            break
print(f"{len(chunks)} morceaux (chunks) a indexer")   # progress message

# 5. Compute the embeddings (article number + title + text)
model = SentenceTransformer(MODEL)              # load the embedding model
to_embed = [f"{c['article']} {c['title']}. {c['text']}" for c in chunks]   # text actually embedded
embeddings = model.encode(to_embed, normalize_embeddings=True, show_progress_bar=True)   # unit vectors

# 6. Save the index
np.save("embeddings.npy", embeddings)           # vectors, same order as chunks
with open("chunks.json", "w", encoding="utf-8") as f:
    json.dump(chunks, f, ensure_ascii=False, indent=2)   # readable JSON, accents kept
print("Base enregistree : chunks.json + embeddings.npy")   # done message
