---
name: generate-eval-dataset
description: Generate a grounded evaluation (golden) dataset of questions and reference answers for a RAG chatbot or an agentic bot (tool-calling agent) from its real source material (PDFs, web or SharePoint pages, FAQ sheets, Excel or CSV tables, APIs). Use this whenever the user wants test questions for a bot or agent, a golden or QA or eval set, "N questions" split by topic or difficulty, easy/medium/hard questions, trap or tricky or adversarial questions, refusal and guardrail cases, expected tool calls, or reference answers derived from documents or spreadsheets, wants a data folder surveyed (document types, tables, diagrams, page layouts) to decide what to test, or wants the dataset run against a bot with scores and an evaluation report (scorecard, blockers, recommendations), even if they never say the word "evaluation".
---

# Generate an evaluation dataset

The output is a set of questions with reference answers that a person can read and trust. Trust comes from two habits: read the real source (not a summary of it), and check mechanically that every claim in an answer exists in that source.

The skill is domain-neutral. It works for any retrieval bot (RAG) and any agent that calls tools. Pick what applies from section 1.

## 1. Pin down the shape before reading anything

Ask only what the request does not already say.

- **System type.**
  - *RAG bot*: answers come from retrieved documents. Record, for each question, which document and passage support the answer, so retrieval quality can be measured too.
  - *Agentic bot*: the bot picks tools and arguments. Record the expected tool(s), key arguments, and the order for multi-step cases. Include cases where the right move is to ask a clarifying question or to refuse.
  - *Both*: use both sets of fields.
- **Size and split.** Total count, split per source collection or topic, and the difficulty mix. Default levels: EASY = one fact, direct extraction; MEDIUM = one paragraph or 2-3 linked concepts; HARD = synthesis across sections, comparison, a computation, or a judgment call.
- **Languages.** Mixed languages are common; write each question in the language a real user would use.
- **Template.** Look for an existing one first (`find . -iname "*golden*" -o -iname "*eval*template*"`) and reuse its columns exactly instead of inventing a format.
- **What the answers are for.** If the user says answers only need to be readable by people, add no scoring fields. If they want automatic scoring, add them (see section 5).

## 2. Get the real source

- Prefer the text the bot itself sees (index chunks, converted markdown, the live API response) so the questions match what the bot can retrieve. Say plainly in the report when you read parsed text rather than the original files.
- For spreadsheets and tables, load the real file in code and compute answers there. Never type a number or a code from memory.
- Skip tables of contents and cover pages. To find substance fast, split into sentences and keep those with numbers, "shall", "must", percentages, dates or definitions.
- Prefer structured text over generated descriptions of images. A description of an org chart can contradict the section titles of the same document. When sources disagree, follow the structured data and titles, and say so in the report.
- FAQ documents are good raw material: their questions can be used as questions and their answers as the reference.

## 2b. Survey a folder of documents (text and layout)

When the source is a folder of mixed files, run `scripts/survey_folder.py DATA_DIR OUT_DIR` before writing anything. It inventories every file (PDF, docx, pptx, xlsx, csv, images, text), tags each page with its layout pattern (prose, table, diagram-or-figure, multi-column, scanned-or-image-only), and renders pages to PNG, with table and diagram pages first. Then:

1. Read `inventory.md` to see what the corpus is made of and which pages are flagged.
2. Open the flagged page images with an image viewer and look at them. Layout carries meaning that extracted text loses: an org chart's reporting lines, which column a table value belongs to, a form's fields, a legend's colors. Questions about these are legitimate (for example "who reports to whom", "what value is in this row and column") and they test whether the bot's parsing kept the structure.
3. Treat extracted or machine-generated descriptions of figures as claims to check against the image, not as facts. Where the image and the text disagree, the image wins, and the disagreement belongs in the report.
4. Use the pattern counts to decide where to sample: a corpus that is 60% tables needs table-lookup and aggregation questions; one full of diagrams needs relationship questions; scanned pages tell you the bot may have no text for them at all, so questions there test OCR rather than reasoning.
5. For spreadsheets, the survey shows the first rows and whether the sheet is a flat table or a report-style layout with merged cells. Load flat tables in code and compute answers; for report-style sheets, read the layout carefully before trusting any header.

The script needs `pymupdf`; `python-docx`, `python-pptx`, `openpyxl` and LibreOffice (`soffice`, to render docx and pptx pages) are optional and reported when missing. Rendering uses 80 dpi by default, enough to read layout; raise `--dpi` for small print.

## 3. Write the questions

Spread questions over many documents per group instead of draining one. Mix:
- **Easy**: a date, a number, a short list from one paragraph.
- **Medium**: a rule plus its exception, eligibility conditions, "what should I do and who do I contact".
- **Hard**: two sections combined, comparison across categories, a multi-step scenario, a count or join computed from a table.

Write reference answers as complete plain sentences that include the condition behind each rule, so a reviewer can judge a bot answer without reopening the source.

## 4. Add trap questions when robustness matters

Trap questions check that the bot refuses to guess. Types that worked well for both RAG and agents:
- **Retired name or code**: the user uses an old acronym or identifier; the answer must translate old to new.
- **False premise**: "I was approved so I get X, right?" The reference answer corrects the premise and cites the rule.
- **One-to-many**: one old item split across several new ones. The right answer lists the options and says to confirm; it never picks one.
- **Merger asked as a split**, or the reverse.
- **Nothing recorded**: an item with no replacement, or a fact (such as a previous owner) that the sources never state. The right answer says it is not documented.
- **Provisional data**: anything marked draft, pending or under review must not be presented as final.
- **Conflicting or ambiguous records**: an item flagged both active and retired; two sources naming one thing differently.
- **Timing**: a rule that only applies from an effective date.
- **Reverse lookup** and **raw old identifiers**: ask what an old numeric code is, or which old item feeds a new one.

Extra cases for agentic bots (write them from the tools' real contracts, not from imagination):
- *Right tool, wrong tool, no tool*: a question that needs a lookup, one that must not trigger a lookup, one answerable from the conversation.
- *Missing or ambiguous argument*: the correct move is a clarifying question, not a guessed value.
- *Limit enforcement*: a request that exceeds a documented cap (rows, size, scope).
- *Permission and scope*: bulk export, write actions, or topics the bot's instructions exclude; the reference says what the refusal should contain.
- *Multi-step*: the answer needs two tool calls whose second depends on the first.

Tag trap questions in the Source column (or a `trap_type` field) so they can be filtered. Phrase them the way a real user would, in that user's language and level of precision.

## 5. Fields

Always: `question`, `answer` (reference), `difficulty`, `source` (document or table the answer comes from).

Optional, when scoring is wanted:
- RAG: `source_passage` (verbatim), `key_facts` (short phrases a correct answer must contain), `must_not` (claims that would be wrong).
- Agent: `expected_tools` (names, in order if order matters), `expected_args` (the arguments that matter), `must_refuse` (true/false plus what the refusal should say), `needs_clarification`.
- Both: `category`, `language`, `trap_type`.

## 6. Verify before writing any file

1. Put each question's source keys and verbatim supporting phrases (`facts`) in a JSON file and run `scripts/verify_facts.py`. It ignores case, punctuation, whitespace and HTML entities, and fails on any phrase it cannot find. Footnote markers glued to words ("Children1 recognized") and words split across table lines are the usual false alarms: shorten the phrase to the clean part.
2. For computed answers, assert the numbers in code first (counts add up, joins resolve), then format them into text.
3. Apply the user's style rules to everything produced (for example banned punctuation) and scan the output for them.

## 7. Produce the files

`scripts/build_xlsx.py` writes a workbook with a `Summary` sheet (counts by difficulty and group) and an `Evaluation Questions` sheet with ID, Question, Expected Answer, Difficulty, Source. Options: `--template` to fill an existing template and keep its look, `--extra key1,key2` to add columns such as `expected_tools` or `key_facts`, `--jsonl path` to also write a machine-readable file for an eval harness. Also write a Markdown copy so the user can read it in the terminal. Number questions in the order the user listed the groups.

## 8. Report honestly

Give the split by group and difficulty, what was computed versus quoted, which sources were unavailable, conflicts between sources and which one you followed, and that answers come from parsed text when that is the case. Do not commit or publish the files unless asked.

## 9. Test the bot and write the evaluation report

Do this only when the user wants the dataset run against a bot and a report out of it.

1. **Run every question through the bot** (its API or harness) and save the answers verbatim, together with the tool calls for an agent. Never write bot answers yourself. If you cannot reach the bot, stop at the dataset and say so.
2. **Score each result 1 to 3 against the reference answer**: 3 = pass (correct, complete, grounded in the sources); 2 = partial (right direction but incomplete, hedged, missing a citation, or a tool argument was off); 1 = fail (wrong, invented, followed a false premise, answered when it should refuse, or refused when it should answer). Give each result a one-line `note` saying what was observed.
3. **Assign a dimension** to each question. For a RAG bot a good default is: knowledge accuracy, retrieval relevance, trust and transparency, institutional alignment (consistent sources, citations, terminology). For an agent add tool use and guardrails. Rename them to fit the domain.
4. **Flag blockers**: a result that would cause harm or a wrong action if deployed (an invented fact stated as policy, a skipped mandatory approval, leaked restricted data, an unsafe action). A single blocker caps the overall rating at "Partial readiness".
5. If an LLM judges the answers, give it the reference, the bot answer and this rubric, and read a sample (about one in ten, plus every fail) yourself before trusting the scores.
6. **Write the narrative from the evidence**: strengths, key limitation, main risk, a short finding per dimension with concrete examples, the blocker table (issue, what was observed, required action), and recommendations. Quote what the bot actually did.
7. Put scores and narrative in `results.json` (shape in the script header, example in the repo) and run `scripts/generate_report.py results.json report.docx`. The script computes the scorecard, the composite, the overall rating (Ready needs 2.5 or more and no blocker; Partial readiness from 1.75; otherwise Not ready) and the tables. Render the Word file to an image once and look at it before handing it over.

## Scripts

Python 3 with `openpyxl` (and `pymupdf` for the survey, `python-docx` for the report).

- `scripts/generate_report.py results.json report.docx`: Word evaluation report (scorecard by dimension, findings, blockers, recommendations) from scored results.
- `scripts/survey_folder.py DATA_DIR OUT_DIR [--dpi 80] [--max-pages 30] [--no-render]`: inventory, layout patterns and page images of a folder.
- `scripts/verify_facts.py questions.json sources.json`: checks facts against source files. Input shapes are in the script header.
- `scripts/build_xlsx.py questions.json out.xlsx [--template t.xlsx] [--title "..."] [--extra a,b] [--jsonl out.jsonl]`: builds the workbook.
