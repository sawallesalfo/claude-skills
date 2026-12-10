# Acme Store example (fictional)

A made-up refund policy, a tool list and eight questions, four for a RAG bot and four for an agent. The bot answers in `results.json` are invented to show the report layout.

Run from this folder:

```bash
S=../../skills/generate-eval-dataset/scripts
python $S/verify_facts.py questions.json sources.json
python $S/build_xlsx.py questions.json dataset.xlsx --title "Acme Store eval" \
  --extra key_facts,trap_type,expected_tools,expected_args,must_refuse,needs_clarification \
  --jsonl dataset.jsonl
python $S/generate_report.py results.json report.docx
```
