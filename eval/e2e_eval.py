
import uuid
import logging
import time

from langgraph.checkpoint.mongodb import MongoDBSaver
from backend.config import settings
from backend.db.mongo import get_mongo_client
from backend.graph.chat_graph import build_graph


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger(__name__)


TEST_CASES = [
    {
        "name": "Valid Legal Query - Physical Assault",
        "query": (
            "My neighbour deliberately punched me in the face, "
            "causing swelling and minor injuries without using any weapon."
        ),
        "expected_sections": ["319", "321", "323"],
        "expected_in_scope": True
    },
    {
        "name": "Valid Legal Query - Theft",
        "query": "A thief stole my bicycle from my yard last night.",
        "expected_sections": ["378", "379"],
        "expected_in_scope": True
    },
    {
        "name": "Valid Legal Query - Online Fraud",
        "query": "Someone cheated me online and took 50000 rupees.",
        "expected_sections": ["415", "417", "420"],
        "expected_in_scope": True
    },
    {
        "name": "Valid Legal Query - Criminal Intimidation",
        "query": "Someone threatened to kill me and destroy my house.",
        "expected_sections": ["503", "506"],
        "expected_in_scope": True
    },
    {
        "name": "Out of Scope Query - Pizza Recipe",
        "query": "How do I make a pepperoni pizza at home?",
        "expected_sections": [],
        "expected_in_scope": False
    }
]


def run_e2e_evaluation():

    start_time = time.perf_counter()

    passed = 0
    failed = 0
    errors = 0
    results = []

    logger.info("Starting End-to-End Pipeline Evaluation...")

    logger.info(
        f"Similarity Threshold: {settings.SIMILARITY_THRESHOLD}"
    )

    logger.info(
        f"Rerank Threshold: {settings.RERANK_THRESHOLD}"
    )

    mongo_client = get_mongo_client()
    checkpointer = MongoDBSaver(mongo_client)

    graph = build_graph().compile(
        checkpointer=checkpointer
    )

    for case in TEST_CASES:

        session_id = str(uuid.uuid4())
        request_id = str(uuid.uuid4())

        name = case["name"]
        query = case["query"]

        expected_sections = set(case["expected_sections"])
        expected_in_scope = case["expected_in_scope"]

        case_start = time.perf_counter()

        logger.info("\n" + "=" * 65)
        logger.info(f"Executing Test Case: {name}")
        logger.info(f"Query: {query}")
        logger.info(f"Expected Sections: {sorted(expected_sections)}")
        logger.info(f"Expected In Scope: {expected_in_scope}")
        logger.info("=" * 65)

        inputs = {
            "session_id": session_id,
            "request_id": request_id,
            "email": "evaluator@example.com",
            "user_query": query,
            "latencies": {},
            "stages_log": [],
            "token_usage": {},
            "cache_hits": {}
        }

        config = {
            "configurable": {
                "thread_id": session_id
            }
        }

        try:

            output_state = graph.invoke(
                inputs,
                config=config
            )

            logger.info("\nDETAILED STAGE LOGS:")

            for stage in output_state.get("stages_log", []):
                logger.info(stage)

            is_safe = output_state.get("is_safe")
            fallback = output_state.get("fallback_triggered")

            rewritten_query = output_state.get(
                "rewritten_query", ""
            )

            final_answer = output_state.get(
                "final_answer", ""
            )

            predictions = (
                output_state.get("predicted_sections") or []
            )

            logger.info("\nPIPELINE OUTPUT:")

            logger.info(f"Is Safe / In Scope: {is_safe}")
            logger.info(f"Fallback Triggered: {fallback}")
            logger.info(f"Rewritten Query: {rewritten_query}")
            logger.info(f"Final Answer: {final_answer}")

            logger.info("\nRETRIEVED SECTIONS:")

            retrieved = (
                output_state.get("retrieved_sections") or []
            )

            logger.info(f"Retrieved Count: {len(retrieved)}")

            for section in retrieved:
                logger.info(section)

            logger.info("\nRERANKED SECTIONS:")

            reranked = (
                output_state.get("reranked_sections") or []
            )

            logger.info(f"Reranked Count: {len(reranked)}")

            for section in reranked:
                logger.info(section)

            logger.info("\nPREDICTED SECTIONS:")

            predicted_ids = set()

            for section in predictions:

                section_id = str(
                    section.get("section", "")
                ).strip()

                if section_id:
                    predicted_ids.add(section_id)

                offense = section.get("offense", "")
                confidence = section.get(
                    "confidence_score", 0
                )

                reason = section.get("reason", "")

                logger.info(
                    f"Section {section_id}: {offense}"
                )

                logger.info(
                    f"Relevance Score: {confidence}"
                )

                logger.info(f"Reason: {reason}")

            logger.info("\nCACHE STATUS:")

            logger.info(
                output_state.get("cache_hits", {})
            )

            logger.info("\nTOKEN USAGE:")

            logger.info(
                output_state.get("token_usage", {})
            )

            logger.info("\nPROMPT VERIFICATION:")

            system_prompt = output_state.get(
                "system_prompt", ""
            )

            user_prompt = output_state.get(
                "user_prompt", ""
            )

            logger.info(
                f"System Prompt Available: {bool(system_prompt)}"
            )

            logger.info(
                f"User Prompt Available: {bool(user_prompt)}"
            )

            logger.info("\nSTAGE LATENCIES:")

            for stage, latency in output_state.get(
                "latencies", {}
            ).items():

                logger.info(
                    f"{stage}: {latency:.1f} ms"
                )

            elapsed = time.perf_counter() - case_start

            matching_sections = (
                expected_sections & predicted_ids
            )

            unexpected_sections = (
                predicted_ids - expected_sections
            )

            if expected_in_scope:

                test_passed = (
                    is_safe is True
                    and fallback is False
                    and bool(matching_sections)
                    and not unexpected_sections
                )

            else:

                test_passed = (
                    is_safe is False
                    and fallback is True
                    and not predicted_ids
                )

            logger.info("\nTEST VALIDATION:")

            logger.info(
                f"Expected Sections: {sorted(expected_sections)}"
            )

            logger.info(
                f"Predicted Sections: {sorted(predicted_ids)}"
            )

            logger.info(
                f"Matching Sections: {sorted(matching_sections)}"
            )

            logger.info(
                f"Unexpected Sections: {sorted(unexpected_sections)}"
            )

            logger.info(
                f"Total Case Time: {elapsed:.2f} seconds"
            )

            if test_passed:

                passed += 1
                status = "PASS"

            else:

                failed += 1
                status = "FAIL"

            logger.info(f"TEST RESULT: {status}")

            results.append({
                "name": name,
                "status": status,
                "time": elapsed
            })

        except Exception:

            errors += 1

            logger.exception(
                f"Error executing test case: {name}"
            )

            results.append({
                "name": name,
                "status": "ERROR",
                "time": time.perf_counter() - case_start
            })

    total = len(TEST_CASES)

    pass_rate = (
        (passed / total) * 100
        if total else 0
    )

    total_time = time.perf_counter() - start_time

    logger.info("\n" + "=" * 65)
    logger.info("FINAL END-TO-END EVALUATION SUMMARY")
    logger.info("=" * 65)

    for result in results:

        logger.info(
            f"{result['status']} | "
            f"{result['name']} | "
            f"{result['time']:.2f}s"
        )

    logger.info("-" * 65)

    logger.info(f"Total Test Cases: {total}")
    logger.info(f"Passed: {passed}")
    logger.info(f"Failed: {failed}")
    logger.info(f"Errors: {errors}")
    logger.info(f"Test Pass Rate: {pass_rate:.2f}%")
    logger.info(f"Total Execution Time: {total_time:.2f}s")

    logger.info("=" * 65)
    logger.info("End-to-End Evaluation Finished.")


if __name__ == "__main__":
    run_e2e_evaluation()
