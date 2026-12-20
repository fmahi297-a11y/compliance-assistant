"""Streamlit web user interface over rag.ask()."""
import streamlit as st                          # web UI framework

# browser tab title and icon (must be the first Streamlit call)
st.set_page_config(page_title="FINMA AML Compliance Assistant", page_icon="⚖️")


@st.cache_resource                              # run once per server process, not on every rerun
def load():
    import rag                                  # loads the embedding model and the index
    return rag


rag = load()                                    # cached rag module

st.title("⚖️ FINMA AML Compliance Assistant")   # page title
st.caption("Questions on the FINMA Anti-Money Laundering Ordinance (AMLO-FINMA, SR 955.033.0) · "
           "local LLM via Ollama · sourced and logged answers")   # subtitle

# question input box with an example placeholder
question = st.text_input("Your question", placeholder="When must a client's identity be verified?")

if st.button("Search", type="primary") and question.strip():   # button clicked with a non-empty question
    with st.spinner("Finding the relevant articles and writing the answer..."):   # loading indicator
        answer, passages = rag.ask(question)    # retrieve -> generate -> log
    st.subheader("Answer")                     # answer section
    st.write(answer)                            # the LLM answer
    st.subheader("Sources consulted")          # sources section
    for c, score in passages:                   # one collapsible block per retrieved chunk
        with st.expander(f"{c['article']} – {c['title']}  (score {score:.2f})"):
            st.write(c["text"])                 # full chunk text
    st.info("Demo prototype: answers must be validated by an analyst.")   # disclaimer
