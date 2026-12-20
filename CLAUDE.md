# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

A local RAG (retrieval-augmented generation) assistant that helps compliance analysts at a Swiss bank query the **OBA-FINMA** anti-money-laundering ordinance (`oba_finma.pdf`, French text). Everything runs locally: embeddings via `sentence-transformers`, generation via **Ollama**. Code comments and docstrings are in English, one per line of code; the Streamlit UI (`app.py`) is in English; the LLM prompt and the terminal UI strings stay in French (written without accents). Keep that convention.

No tests, no linter. Dependencies are pinned in `requirements.txt` (venv in `venv/`, Python 3.13). User-facing docs and the operating procedure live in `README.md` (French) — update it when behaviour, parameters or commands change. `.gitignore` excludes `venv/`, `__pycache__/` and `journal.csv` (audit log with user names — must never be committed). `.streamlit/config.toml` disables Streamlit usage telemetry and binds to localhost — keep it (the project must not send data outside the machine).

## Commands

Run from the repo root (scripts use relative paths to the PDF and index files). Windows venv:

```powershell
.\venv\Scripts\python.exe build_index.py   # rebuild chunks.json + embeddings.npy from the PDF
.\venv\Scripts\python.exe search.py        # interactive retrieval only (top 3 chunks)
.\venv\Scripts\python.exe ask.py           # terminal UI over rag.ask()
.\venv\Scripts\streamlit.exe run app.py  # web UI over rag.ask()
.\venv\Scripts\python.exe test.py          # sanity check: PDF reading + embedding similarity
```

`ask.py`/`app.py` require the local Ollama server running with the model named in `rag.LLM` (`qwen3.5:4b`, called with `think=False`). Nothing may be sent outside the machine: `rag.py` sets `HF_HUB_OFFLINE=1` before importing sentence-transformers so the cached model is used; set it yourself for `build_index.py`/`search.py`. Reference test questions: "Quand faut-il vérifier l'identité d'un client ?", "Qu'est-ce qu'une personne politiquement exposée ?" (OBA-FINMA has no definition, it refers to art. 2a LBA), "Quel est le taux d'intérêt de la BNS ?" (must return exactly the fallback string), plus the English versions "What is a politically exposed person?" and "What is the SNB interest rate?" (must return exactly `I cannot find the answer in the AMLO-FINMA.`). `search.py` and `ask.py` are interactive `input()` loops — empty line exits — so to test them non-interactively, pipe the questions on stdin (`ask.py` stops cleanly on EOF). `app.py` can be tested headless with `streamlit.testing.v1.AppTest`.

## Architecture

The scripts are numbered "steps" of a tutorial-style pipeline:

1. **`build_index.py`** (offline indexing): extracts PDF text with `pypdf` → drops noise lines via regex list (running headers, page numbers `n / m`, RS number `955.033.0`, footnotes, chapter/section headings) → splits on `Art. N` boundaries → chunks long articles into 100-word windows with 20-word overlap (the embedding model truncates at ~128 tokens) → embeds `"{article} {title}. {text}"` with normalized vectors → writes `chunks.json` (list of `{article, title, text}`) and `embeddings.npy` (row-aligned with `chunks.json`).
2. **`search.py`**: retrieval only — cosine similarity is a plain dot product because embeddings are normalized.
3. **`rag.py`** (shared core, imported by `ask.py` and `app.py`): `ask()` = `retrieve()` (top-`TOP_K` chunks) → `generate()` (Ollama chat, `temperature=0`, system prompt: answer only from excerpts, cite articles like `(Art. 44)`, report partial answers/references to other laws such as the LBA, and use the exact fallback `Je ne trouve pas la réponse dans l'OBA-FINMA.` only when no excerpt covers the topic; strips `<think>` blocks; if `language()` detects an English question, a second LLM call translates the French answer with the `TRANSLATE` prompt, and the French fallback maps to the fixed `FALLBACK_EN` string in code — asking the model to answer in English directly degraded answers and broke the exact fallback, so keep generation in French) → `log()` appends an audit row to `journal.csv` (`;`-separated, utf-8-sig for Excel: date, Windows user, question, answer, source articles, model). Importing `rag` loads the embedder and index; `app.py` wraps it in `st.cache_resource`.

Invariants to preserve:
- The embedding model `paraphrase-multilingual-MiniLM-L12-v2` is hard-coded separately in each script; the query model must match the indexing model. Changing chunking or the model requires re-running `build_index.py`.
- `chunks.json` and `embeddings.npy` must stay in sync (same order/length) — they are generated artifacts, regenerate rather than hand-edit.
- Article-number parsing assumes article numbers are 1–2 digits (+ optional letter): footnote markers are glued to the number in the extracted text (`Art. 3541` = Art. 35 + footnote 41), so `(\d{1,2}[a-z]?)(\d*)` deliberately discards the trailing digits.
- Line-break hyphenation is rejoined with `(\w)-\n([a-zà-ÿ])` *before* lines are flattened; groups of repealed articles (`Art. 30 à 34`) are skipped. Single repealed articles (4, 54, 76) have no title line and are dropped by the parser — that is expected.
- Known limitation: the PDF annex (money-laundering indicators, `3.2.x`) is not split out and ends up appended to `Art. 79` chunks.
