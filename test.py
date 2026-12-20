"""Sanity check: PDF text extraction and embedding similarity."""
from pypdf import PdfReader                                      # PDF reader
from sentence_transformers import SentenceTransformer, util     # embedding model + cosine helper

# 1. Read the PDF
reader = PdfReader("oba_finma.pdf")                  # open the OBA-FINMA ordinance
print("Nombre de pages :", len(reader.pages))       # print the page count
print(reader.pages[2].extract_text()[:500])         # print the first 500 characters of page 3

# 2. Test the embeddings
model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")   # multilingual embedding model
# encode two related sentences and one unrelated sentence
v = model.encode(["client sous sanctions", "personne visée par un embargo", "menu de la cantine"])
print("Sanctions / embargo :", float(util.cos_sim(v[0], v[1])))   # related pair: should be high
print("Sanctions / cantine :", float(util.cos_sim(v[0], v[2])))   # unrelated pair: should be low
