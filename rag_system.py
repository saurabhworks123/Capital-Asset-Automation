"""
Category RAG System
-------------------
Vector-database-backed RAG system for mapping audit report categories
to listing categories.

Components:
  - ChromaDB              : persistent local vector database
  - sentence-transformers : local embeddings (no API cost)
  - Google Gemini API     : LLM reranking and reasoning

Integration usage:
    from rag_system import CategoryRAG

    rag = CategoryRAG(gemini_api_key="AIza...")
    rag.load_from_excel("report_categories.xlsx", "listing_categories.xlsx")
    rag.build_index()

    result = rag.query("Furniture, equipment, and vehicles")
    print(result)
"""

import os
import json
import logging
from pathlib import Path
from typing import Optional

import pandas as pd
import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer
import google.generativeai as genai
from dotenv import load_dotenv
load_dotenv()  # Load environment variables from .env file (if present)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# Recommended embedding models  (pass as embed_model= to CategoryRAG)
#
#   "BAAI/bge-small-en-v1.5"  ← RECOMMENDED  130 MB  best retrieval accuracy
#   "all-MiniLM-L6-v2"        ← lightweight   80 MB  good general purpose
#   "all-mpnet-base-v2"       ← balanced      420 MB strong quality
#   "BAAI/bge-large-en-v1.5"  ← highest acc  1.3 GB  slow on CPU
#
# BGE models are fine-tuned specifically for retrieval (MTEB leaderboard) and
# outperform MiniLM / MPNet on short-text similarity tasks like this one.
# ─────────────────────────────────────────────────────────────────────────────

# ─────────────────────────────────────────────────────────────────────────────
# Domain keyword enrichments injected at index-build time.
# Short category names embed poorly in isolation; these expansions give the
# model more semantic surface to work with (e.g. "Machinery" alone is vague).
# ─────────────────────────────────────────────────────────────────────────────
CATEGORY_ENRICHMENTS = {
    "Mutual Help dwellings":                 "residential housing dwelling units homes apartments",
    "Vehicles":                              "cars trucks vans fleet automobiles transportation motor",
    "Machinery":                             "heavy equipment tools mechanical apparatus machinery industrial water system",
    "Building and Improvement":              "buildings structures improvements construction land real estate property facilities",
    "Office Equipment":                      "office furniture computers printers scanners supplies",
    "Intangible Assets":                     "software website development intellectual property licenses intangible",
    "Other":                                 "miscellaneous general unclassified other assets",
    "Rental dwellings and other structures": "rental housing dwelling units structures leased",
    "Computer and IT Equipment":             "computers laptops servers IT technology hardware software digital",
    "Furniture and Fixtures":               "furniture fixtures tables chairs desks cabinets",
    "Leasehold Improvements":               "leasehold improvements tenant renovations leased space",
    "Construction in Progress":              "cip construction work in progress capital project unfinished building infrastructure development asset under construction",
}

# Gemini model — swap to "gemini-1.5-pro" for higher accuracy at higher cost
GEMINI_MODEL = "gemini-2.5-flash"


class CategoryRAG:
    """
    RAG pipeline for semantic category mapping.

    Workflow:
        1. load_from_excel() or load_from_lists()  – ingest categories
        2. build_index()                            – embed into ChromaDB
        3. query(category)                          – retrieve + LLM rerank
        4. map_all(save_path=...)                   – batch process all
    """

    COLLECTION_NAME = "listing_categories"

    def __init__(
        self,
        embed_model: str = "BAAI/bge-small-en-v1.5",
        chroma_path: str = "./chroma_db",
        gemini_api_key: Optional[str] = None,
        gemini_model: str = GEMINI_MODEL,
        top_k: int = 5,
    ):
        """
        Args:
            embed_model    : HuggingFace model for local embeddings.
                             Recommended: "BAAI/bge-small-en-v1.5"
            chroma_path    : Directory for ChromaDB persistence.
            gemini_api_key : Google AI API key. Falls back to GEMINI_API_KEY env var.
                             Get yours at https://aistudio.google.com/app/apikey
            gemini_model   : Gemini model name. Default: "gemini-2.5-flash".
            top_k          : Vector candidates passed to the LLM for reranking.
        """
        self.top_k = top_k
        self.gemini_model = gemini_model

        logger.info("Loading embedding model: %s", embed_model)
        self.embedder = SentenceTransformer(embed_model)

        logger.info("Initialising ChromaDB at: %s", chroma_path)
        self.chroma = chromadb.PersistentClient(
            path=chroma_path,
            settings=Settings(anonymized_telemetry=False),
        )

        # ── Gemini setup ──────────────────────────────────────────────────────
        api_key = os.getenv("GOOGLE_API_KEY")
        if not api_key:
            raise ValueError(
                "Gemini API key required. Pass gemini_api_key= or set the "
                "GEMINI_API_KEY environment variable.\n"
                "Get your key at: https://aistudio.google.com/app/apikey"
            )
        genai.configure(api_key=api_key)
        self.llm = genai.GenerativeModel(gemini_model)
        logger.info("Gemini model ready: %s", gemini_model)

        self.report_categories: list[str] = []
        self.listing_categories: list[str] = []
        self._collection = None

    # ──────────────────────────────────────────────────────────────────────────
    # Data ingestion
    # ──────────────────────────────────────────────────────────────────────────

    def load_from_excel(self, report_path: str, listing_path: str) -> None:
        """Load categories from the two Excel files."""
        rc_df = pd.read_excel(report_path)
        lc_df = pd.read_excel(listing_path)

        self.report_categories  = rc_df[rc_df.columns[0]].dropna().str.strip().tolist()
        self.listing_categories = lc_df[lc_df.columns[0]].dropna().str.strip().tolist()

        logger.info(
            "Loaded %d report categories and %d listing categories",
            len(self.report_categories),
            len(self.listing_categories),
        )

    def load_from_lists(
        self,
        report_categories: list[str],
        listing_categories: list[str],
    ) -> None:
        """Load categories directly from Python lists (for programmatic integration)."""
        self.report_categories  = [c.strip() for c in report_categories]
        self.listing_categories = [c.strip() for c in listing_categories]
        logger.info(
            "Loaded %d report categories and %d listing categories",
            len(self.report_categories),
            len(self.listing_categories),
        )

    # ──────────────────────────────────────────────────────────────────────────
    # Index building
    # ──────────────────────────────────────────────────────────────────────────

    def _enrich(self, category: str) -> str:
        """Append domain keywords to improve embedding recall."""
        extra = CATEGORY_ENRICHMENTS.get(category, "")
        return f"{category} {extra}".strip()

    def build_index(self, force_rebuild: bool = False) -> None:
        """
        Embed listing categories and store them in ChromaDB.
        Index is persisted on disk — subsequent calls reuse it automatically
        unless force_rebuild=True.
        """
        if not self.listing_categories:
            raise RuntimeError("Call load_from_excel() or load_from_lists() first.")

        existing = [c.name for c in self.chroma.list_collections()]
        if self.COLLECTION_NAME in existing:
            if force_rebuild:
                logger.info("Deleting existing collection for rebuild.")
                self.chroma.delete_collection(self.COLLECTION_NAME)
            else:
                logger.info("Reusing existing ChromaDB collection (pass force_rebuild=True to re-embed).")
                self._collection = self.chroma.get_collection(self.COLLECTION_NAME)
                return

        self._collection = self.chroma.create_collection(
            name=self.COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )

        enriched   = [self._enrich(c) for c in self.listing_categories]
        logger.info("Embedding %d listing categories...", len(enriched))
        embeddings = self.embedder.encode(enriched, show_progress_bar=True).tolist()

        self._collection.add(
            ids        = [str(i) for i in range(len(self.listing_categories))],
            embeddings = embeddings,
            documents  = self.listing_categories,
            metadatas  = [{"original": c} for c in self.listing_categories],
        )
        logger.info("Index built with %d vectors.", len(self.listing_categories))

    # ──────────────────────────────────────────────────────────────────────────
    # Retrieval (vector search)
    # ──────────────────────────────────────────────────────────────────────────

    def _retrieve(self, report_category: str) -> list[dict]:
        """Vector search: return top-k listing categories with cosine similarity scores."""
        if self._collection is None:
            raise RuntimeError("Call build_index() before querying.")

        query_vec = self.embedder.encode([report_category]).tolist()
        results   = self._collection.query(
            query_embeddings=query_vec,
            n_results=min(self.top_k, len(self.listing_categories)),
        )

        hits = []
        for doc, meta, dist in zip(
            results["documents"][0],
            results["metadatas"][0],
            results["distances"][0],
        ):
            hits.append({
                "listing_category": doc,
                "cosine_similarity": round(1 - dist, 4),  # chroma returns distance
            })
        return hits

    # ──────────────────────────────────────────────────────────────────────────
    # Reranking (Gemini LLM)
    # ──────────────────────────────────────────────────────────────────────────

    def _rerank(self, report_category: str, candidates: list[dict]) -> dict:
        """Ask Gemini to select which listing categories truly match and explain why."""
        candidate_str = "\n".join(
            f"  - {h['listing_category']} (similarity: {h['cosine_similarity']})"
            for h in candidates
        )
        all_listing = "\n".join(f"  - {c}" for c in self.listing_categories)

        prompt = f"""You are an expert accountant specialising in asset classification for government and housing authority audits.

ALL available listing categories:
{all_listing}

Audit report category to map: "{report_category}"

Top vector-search candidates (pre-screened by semantic similarity):
{candidate_str}

Task: Decide which listing categories from the FULL list above should be combined to
represent "{report_category}" in a consolidated financial report.
You may include listing categories NOT in the pre-screened candidates if clearly relevant.

Rules:
- Use ONLY exact listing category names from the full list above
- A report category may map to one or multiple listing categories
- If nothing fits, use ["Other"]
- "Total capital assets" type categories should map to all applicable categories

Return ONLY valid JSON — no markdown fences, no explanation outside the JSON:
{{
  "report_category": "{report_category}",
  "matched_listing_categories": ["exact name 1", "exact name 2"],
  "confidence": "high | medium | low",
  "reasoning": "one concise sentence explaining the mapping"
}}"""

        response = self.llm.generate_content(prompt)
        raw = response.text.strip().replace("```json", "").replace("```", "").strip()

        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            logger.warning("JSON parse failed for '%s'. Raw: %s", report_category, raw)
            return {
                "report_category": report_category,
                "matched_listing_categories": [candidates[0]["listing_category"]] if candidates else ["Other"],
                "confidence": "low",
                "reasoning": "Fallback: could not parse LLM response.",
            }

    # ──────────────────────────────────────────────────────────────────────────
    # Public query API
    # ──────────────────────────────────────────────────────────────────────────

    def query(self, report_category: str) -> dict:
        """
        Map a single report category to listing categories.

        Returns:
            {
                "report_category": str,
                "matched_listing_categories": list[str],
                "confidence": "high" | "medium" | "low",
                "reasoning": str,
                "vector_candidates": list[dict],
            }
        """
        candidates = self._retrieve(report_category)
        result     = self._rerank(report_category, candidates)
        result["vector_candidates"] = candidates
        return result

    def map_all(self, save_path: Optional[str] = None) -> list[dict]:
        """
        Map every loaded report category.

        Args:
            save_path: Optional output path (.json or .xlsx)

        Returns:
            List of result dicts, one per report category.
        """
        if not self.report_categories:
            raise RuntimeError("No report categories loaded.")

        results = []
        total   = len(self.report_categories)
        for i, cat in enumerate(self.report_categories, 1):
            logger.info("[%d/%d] Mapping: %s", i, total, cat)
            results.append(self.query(cat))

        if save_path:
            self._save(results, save_path)

        return results

    # ──────────────────────────────────────────────────────────────────────────
    # Persistence
    # ──────────────────────────────────────────────────────────────────────────

    def _save(self, results: list[dict], path: str) -> None:
        ext = Path(path).suffix.lower()

        if ext == ".json":
            with open(path, "w", encoding="utf-8") as f:
                json.dump(results, f, indent=2)
            logger.info("Results saved to %s", path)

        elif ext == ".xlsx":
            rows = [
                {
                    "Report Category":            r["report_category"],
                    "Matched Listing Categories":  ", ".join(r["matched_listing_categories"]),
                    "Confidence":                  r["confidence"],
                    "Reasoning":                   r["reasoning"],
                }
                for r in results
            ]
            pd.DataFrame(rows).to_excel(path, index=False)
            logger.info("Results saved to %s", path)

        else:
            raise ValueError(f"Unsupported format: '{ext}'. Use .json or .xlsx")
