
import logging
import cohere
from groq import Groq
from pymongo import MongoClient
from backend.config import settings
from backend.db.pinecone_db import query_hybrid

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Hand-labeled query set for testing Recall@5
TEST_DATASET = [
    {
        "query": "A person killed another man with a weapon during a fight",
        "expected_section": "302"
    },
    {
        "query": "He stole my laptop from my desk while I was away",
        "expected_section": "379"
    },
    {
        "query": "Someone cheated me online by promising double returns and taking 50,000 rupees",
        "expected_section": "420"
    },
    {
        "query": "He slapped me and punched me in the face, causing minor injuries",
        "expected_section": "323"
    },
    {
        "query": "He threatened to kill me and destroy my house if I go to the police",
        "expected_section": "506"
    }
]


def clean_description(desc: str) -> str:
    if not desc:
        return ""

    for marker in ["Cited by", "Cited By", "cited by", "CITED BY"]:
        if marker in desc:
            desc = desc.split(marker)[0]

    return desc.strip()


def expand_candidates_with_related(candidates: list, db_collection) -> list:

    related_map = {
        "300": ["302", "301", "304", "304A", "304B", "307", "308"],
        "302": ["300"],
        "378": ["379", "380", "381", "382"],
        "379": ["378"],
        "503": ["506", "504", "507"],
        "506": ["503"],
        "319": ["323"],
        "321": ["323"],
        "323": ["319", "321"],
        "320": ["325"],
        "322": ["325"],
        "325": ["320", "322"],
        "415": ["417", "418", "419", "420"],
        "416": ["419"],
        "417": ["415"],
        "420": ["415", "417"]
    }

    existing_sections = {
        c["metadata"]["section"] for c in candidates
    }

    expanded = list(candidates)
    sections_to_fetch = []

    for c in candidates:
        sec = c["metadata"]["section"]

        if sec in related_map:
            for related_sec in related_map[sec]:

                if related_sec not in existing_sections:
                    sections_to_fetch.append(related_sec)
                    existing_sections.add(related_sec)

    if sections_to_fetch:

        related_docs = list(
            db_collection.find({
                "section": {"$in": sections_to_fetch}
            })
        )

        for doc in related_docs:

            new_cand = {
                "id": f"{doc['section']}_expanded",
                "score": 0.3,
                "metadata": {
                    "section": doc["section"],
                    "url": doc.get("url", ""),
                    "offense": doc.get("offense", ""),
                    "punishment": doc.get("punishment", ""),
                    "cognizable": doc.get("cognizable", ""),
                    "bailable": doc.get("bailable", ""),
                    "court": doc.get("court", ""),
                    "description": doc.get("description", ""),
                    "text": (
                        f"IPC Section {doc['section']} - "
                        f"{doc.get('offense', '')}: "
                        f"{doc.get('description', '')}"
                    ),
                    "source": "expanded"
                }
            }

            expanded.append(new_cand)

    return expanded


def rewrite_query(query: str, groq_client) -> str:

    rewrite_prompt = (
        "You are an intent classifier and legal query expander. "
        "Expand the user query to include relevant legal keywords, "
        "synonyms, and specific conditions under the Indian Penal "
        "Code (IPC). Return ONLY the expanded, standalone query text."
    )

    try:
        completion = groq_client.chat.completions.create(
            messages=[
                {
                    "role": "system",
                    "content": rewrite_prompt
                },
                {
                    "role": "user",
                    "content": query
                }
            ],
            model=settings.GROQ_REWRITE_MODEL
        )

        content = completion.choices[0].message.content

        return content.strip() if content else query

    except Exception as e:
        logger.error(f"Error rewriting query: {e}")
        return query


def run_retrieval_evaluation():

    logger.info("Starting Retrieval Evaluation (Recall@5)...")

    # Validate required API keys
    if not all([
        settings.GROQ_API_KEY,
        settings.PINECONE_API_KEY,
        settings.COHERE_API_KEY,
        settings.MONGODB_URI
    ]):
        logger.error("Missing required configuration in .env!")
        return

    # Connect to MongoDB Atlas
    mongo_client = MongoClient(
        settings.MONGODB_URI,
        serverSelectionTimeoutMS=15000
    )

    try:
        mongo_client.admin.command("ping")
        logger.info("MongoDB connected successfully.")

    except Exception as e:
        logger.error(f"MongoDB connection failed: {e}")
        mongo_client.close()
        return

    db = mongo_client.ipc_finder
    db_collection = db.ipc_sections

    # Initialize API clients
    cohere_client = cohere.Client(
        api_key=settings.COHERE_API_KEY
    )

    cohere_client_v2 = cohere.ClientV2(
        api_key=settings.COHERE_API_KEY
    )

    groq_client = Groq(
        api_key=settings.GROQ_API_KEY
    )

    hits = 0
    errors = 0
    total = len(TEST_DATASET)

    for idx, test_case in enumerate(TEST_DATASET):

        raw_query = test_case["query"]
        expected = test_case["expected_section"].strip().upper()

        logger.info(f"\n--- Test Case {idx + 1}/{total} ---")
        logger.info(f"Raw Query: '{raw_query}'")
        logger.info(f"Expected Section: {expected}")

        try:

            # 1. Rewrite query
            query = rewrite_query(raw_query, groq_client)
            logger.info(f"Rewritten Query: '{query}'")

            # 2. Generate Cohere embedding
            res = cohere_client.embed(
                texts=[query],
                model="embed-english-v3.0",
                input_type="search_query"
            )

            embedding = res.embeddings[0]

            # 3. Pinecone hybrid retrieval
            candidates = query_hybrid(
                dense_vector=embedding,
                query_text=query,
                top_k=20,
                alpha=0.7
            )

            if not candidates:
                logger.warning("No candidates found in Pinecone.")
                logger.warning("Result: MISS")
                continue

            logger.info(
                f"Retrieved {len(candidates)} candidates."
            )

            # 4. Expand related IPC sections
            candidates = expand_candidates_with_related(
                candidates,
                db_collection
            )

            logger.info(
                f"Candidates after expansion: {len(candidates)}"
            )

            # 5. Prepare documents for reranking
            doc_texts = []

            for d in candidates:

                offense = d["metadata"].get("offense") or ""

                desc = clean_description(
                    d["metadata"].get("description")
                    or d["metadata"].get("text")
                    or ""
                )

                doc_texts.append(
                    f"Offense: {offense}\nDescription: {desc}"
                )

            # 6. Cohere reranking
            rerank_res = cohere_client_v2.rerank(
                model="rerank-v3.5",
                query=query,
                documents=doc_texts,
                top_n=min(5, len(doc_texts))
            )

            # 7. Extract top five IPC sections
            top_5_sections = []

            for r in rerank_res.results:

                cand = candidates[r.index]

                section = str(
                    cand["metadata"].get("section", "")
                ).strip().upper()

                top_5_sections.append(section)

            logger.info(
                f"Top 5 Reranked Sections: {top_5_sections}"
            )

            # 8. Check whether expected section was retrieved
            if expected in top_5_sections:
                logger.info("Result: HIT")
                hits += 1

            else:
                logger.warning("Result: MISS")

        except Exception as e:
            errors += 1
            logger.error(f"Error evaluating test case: {e}")

    # 9. Calculate final evaluation metrics
    recall_at_5 = (hits / total) * 100

    logger.info("\n=====================================")
    logger.info("Evaluation Completed!")
    logger.info(f"Total Queries: {total}")
    logger.info(f"Successful Hits: {hits}")
    logger.info(f"Misses: {total - hits - errors}")
    logger.info(f"Errors: {errors}")
    logger.info(f"Recall@5: {recall_at_5:.2f}%")
    logger.info("=====================================")

    mongo_client.close()


if __name__ == "__main__":
    run_retrieval_evaluation()
