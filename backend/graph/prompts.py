from __future__ import annotations
import json

SYSTEM_PROMPT = (
    "You are an expert Indian Penal Code legal assistant. "
    "You MUST ONLY use the IPC sections provided in the CONTEXT below. "
    "Do NOT use your own knowledge, training data, or any external information. "
    "If none of the provided sections are relevant to the user's situation, "
    "return an empty predicted_sections array instead of guessing. "
    "Do NOT invent, fabricate, or hallucinate section numbers, offenses, "
    "punishments, or classifications that are not explicitly present in the CONTEXT. "
    "Every section you predict MUST exist in the CONTEXT provided."
)

def build_user_prompt(fir_text: str, retrieved_sections: list[dict]) -> str:
    context = json.dumps(retrieved_sections, ensure_ascii=False, indent=2)
    return (
        "CONTEXT (use ONLY these sections, do NOT add any section not listed here):\n"
        f"{context}\n\n"
        "USER FIR:\n"
        f"{fir_text}\n\n"
        "TASK:\n"
        "From the CONTEXT above, predict the most relevant IPC sections for this FIR. "
        "You MUST only pick sections that exist in the CONTEXT. "
        "Do NOT add any section from your own knowledge.\n\n"
        "Return JSON ONLY in this format:\n\n"
        "{\n"
        '  "predicted_sections": [\n'
        "    {\n"
        '      "section": "",\n'
        '      "offense": "",\n'
        '      "punishment": "",\n'
        '      "confidence_score": "",\n'
        '      "reason": ""\n'
        "    }\n"
        "  ]\n"
        "}"
    )
