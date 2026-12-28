"""Small RAG: retrieve FAQ/price entries, answer only from them, otherwise hand off.

Retrieval is keyword based so it runs offline and is easy to explain.
An entry is used only if it covers most of the words in the question.
"""
import re

from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever

from app import config, llm

SYNONYMS = {"costs": "cost", "price": "cost", "charge": "cost", "charges": "cost", "fee": "cost", "fees": "cost",
            "kharcha": "cost", "paisa": "cost", "much": "", "kitna": "cost", "kitne": "cost",
            "repairs": "repair", "theek": "repair", "thik": "repair", "payment": "pay", "guarantee": "warranty"}
STOPWORDS = set("how what when can do does is are the a an will be i my you your to of for it there "
                "and on in me we please kya hai hoga hota ka ki ke mein se ko karne karenge lagega".split())
MIN_COVERAGE = 0.75


def tokens(text: str) -> set[str]:
    words = (SYNONYMS.get(w, w) for w in re.findall(r"[a-z]+", text.lower()))
    return {w for w in words if w and w not in STOPWORDS}


def load_documents() -> list[Document]:
    text = (config.ROOT / "data" / "faq.md").read_text(encoding="utf-8")
    docs = []
    for block in text.split("## ")[1:]:
        title, keywords, answer = block.strip().split("\n", 2)
        docs.append(Document(page_content=answer.strip(),
                             metadata={"title": title, "keywords": keywords.removeprefix("keywords:")}))
    return docs


class FaqRetriever(BaseRetriever):
    def _get_relevant_documents(self, query: str, *, run_manager=None) -> list[Document]:
        wanted = tokens(query)
        if not wanted:
            return []
        scored = []
        for doc in load_documents():
            have = tokens(doc.metadata["title"] + " " + doc.metadata["keywords"])
            coverage = len(wanted & have) / len(wanted)
            if coverage >= MIN_COVERAGE:
                # Tie-break: prefer the more specific entry.
                scored.append((coverage, len(wanted & have) / len(have), doc))
        return [d for *_, d in sorted(scored, key=lambda s: s[:2], reverse=True)[:2]]


def answer_question(question: str) -> tuple[bool, str]:
    docs = FaqRetriever().invoke(question)
    if docs:
        context = "\n\n".join(d.page_content for d in docs)
        result = llm.faq_answerer().invoke({"context": context, "question": question})
        if result.answerable:
            return True, result.answer
    return False, "I don't know that. I will ask a team member to get back to you."
