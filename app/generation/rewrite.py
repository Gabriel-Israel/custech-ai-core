from app.generation.llm import LLMUnavailable, generate, llm_enabled

INSTRUCTION = """Rewrite the student's latest message as a question that makes sense on its own.
- The PREVIOUS question sets the current topic. A vague message such as "more details", "explain", "why" or "what about him" refers to the PREVIOUS question, never to an older one.
- Use OLDER questions only for a detail that is still missing and belongs to the same topic, such as the programme in a chain of fee questions.
- If the latest message is already complete or starts a new topic, return it unchanged.
Do not answer it. Reply with the question only, in the student's language."""


def standalone(question: str, history: list[str]) -> str:
    if not history or not llm_enabled():
        return question
    older = "\n".join(f"- {h[:500]}" for h in history[:-1]) or "(none)"
    content = (f"OLDER questions:\n{older}\n\n"
               f"PREVIOUS question: {history[-1][:500]}\n\n"
               f"Latest message: {question}")
    try:
        text = generate([
            {"role": "system", "content": INSTRUCTION},
            {"role": "user", "content": content},
        ])
    except LLMUnavailable:
        return question
    return text.strip()[:500] or question