# CUSTECH AI Core: project log

A centralized AI platform for the CUSTECH digital ecosystem. First application: CUSTECH Bot.
Planned applications in the proposal: Campus Guide AI and TechCompass AI.

## Architecture (as of 30 Dec 2026)
- Sources: university website and portal pages, Student Handbook 2025, Fee Schedule 2025/2026,
  Computing Curriculum 2025-2026, hand-collected contact facts
- Loaders (scripts/) -> data/raw (JSON) -> chunker -> data/processed/chunks.json
- Index: ChromaDB with bge-small-en-v1.5 embeddings (page title prepended)
- Search: embeddings + BM25, reciprocal rank fusion, top 2 of each reserved
- Context: best 4 passages + up to 2 from other sources
- Writer: Gemini (gemini-3.5-flash-lite), falls back to showing passages
- API: FastAPI with cache, rate limit, daily cap, question and feedback logs
- Frontend: web/index.html

## Decisions
| Decision | Reason |
|---|---|
| Retrieval built and measured before the language model | No model key at first; failures easier to locate |
| Tables and long lists kept whole | Partial lists were presented as if complete |
| Reranker tested, left off | No gain on reworded questions, about 3.5 s slower |
| Refusal handled by the prompt, not a score threshold | Unanswerable questions scored higher than some correct ones |
| Source PDFs not committed to Git | They belong to the university |

## Retrieval results (hit@1 / hit@3 / hit@5, %)
Question sets and sources grew over time, so compare only rows with the same set.

| Stage | Questions | Result |
|---|---|---|
| Baseline, 8 web pages | 17 | 76 / 88 / 88 |
| Footer-note fix | 17 | 82 / 94 / 94 |
| Chunk size 800 -> 500 | 17 | 82 / 94 / 94 |
| Page title prefix | 17 | 88 / 94 / 94 |
| Hybrid search with reserved slots | 17 | 88 / 94 / 100 |
| 18 web pages and contact facts | 23 | 87 / 96 / 100 |
| Handbook added | 32 | 75 / 91 / 94 (strict mission question) |
| Lists kept with their lead-in | 32 | 81 / 97 / 100 |
| Dean's phone questions added | 34 | 76 / 97 / 100 |
| Fees, curriculum and handbook tables, minilm | 48 | 73 / 92 / 96 |
| Same, bge-small | 48 | 73 / 94 / 98 |
| Same, bge-small + reranker | 48 | 83 / 96 / 98 |
| Reworded questions, minilm | 12 | 42 / 67 / 75 |
| Reworded questions, bge-small | 12 | 42 / 75 / 75 |
| Reworded questions, bge-small + reranker | 12 | 42 / 67 / 67 |

## Answer tests
24 questions, 21 passed the automatic checks. Two of the flags were correct answers that the
check worded too narrowly; one was a real gap (website mission statement not retrieved).

## Evaluation cautions
- Several changes were tuned on the same questions they were scored on.
- Some test expectations were corrected after results were seen (address, mission).
- The reworded set is small (12 questions).

## Known gaps and items to confirm with the university
- Reworded questions on money matters, grade A and first class are missed
- "Which programme has a 600 level fee?" is missed
- Fee schedule is 2025/2026; calendar and admissions are 2026/2027
- Agriculture non-indigene fee (268,650) looks unusual
- Seven course codes carry different credit units in different departments
- Website and handbook differ on officeholders and mission; website footer address is wrong
- Course lists cover the computing faculty only

## 31 Dec 2026
- New frontend (responsive, dark mode, chat history, feedback)
- Follow-up questions: rewritten by the model using up to 3 earlier questions, with the
  latest one setting the topic. Checked by hand only; costs one extra model call each.

- Added 2026/2027 admission requirements (56 courses, 9 faculties), replacing the website
  cut-off page. Retrieval: hit@1 34/48, hit@3 44/48, hit@5 47/48.
- To confirm: Architecture cut-off (160 in the PDF, 180 on the website).

- Added wording for grading and degree class, and a "money matters" note. Reworded set:
  58 / 100 / 100 (was 42 / 75 / 75). These were targeted fixes for known misses, so this
  is not independent evidence. Remaining miss: 600-level fee (comparison across entries).

- CampusGuidian connected to the AI Core: report suggestions (title, category, urgency)
  and a help chat that searches only its own help text. First triage test on 14 made-up
  reports: 12/14 category, 13/14 priority, no urgent report missed.