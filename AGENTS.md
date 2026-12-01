# AGENTS.md

Instructions, guidelines, and execution standards for autonomous agents working in this repository.

## Engineering Principles (Karpathy Discipline)
- **Minimal Diff Principle**: Every mutated line is a potential bug vector. Keep diffs tight and focused.
- **Preserve Surrounding Context**: Retain comments, docstrings, type hints, and existing signatures.
- **Respect Patterns**: Adhere to established error handling, schema models, and naming styles.
- **Empirical Verification**: Never declare work complete without actively playtesting the live application yourself as a genuine user testing each aspect (do not code static playtest files).
- **Anti-Hallucination Grilling**: Whenever you are uncertain, making an assumption, or potentially hallucinating about any file, symbol, requirement, or behavior, STOP and grill the user (`ask_question`) to clarify those assumptions and hallucinations BEFORE taking any action on them.
- **Completion Checklist (Required on Every Prompt)**: Before saying work is done:
  1. Run lint, typecheck and the full test suite, and show the output.
  2. List every file changed and why.
  3. List anything skipped, stubbed, mocked or hard-coded.
  4. List assumptions made that the user should confirm.
  Do not describe work as complete if any test is failing or skipped.

## Agent Skills & Conventions

### Issue tracker
Local markdown issue tracking under `.scratch/`. See `docs/agents/issue-tracker.md`.

### Domain docs
Single-context domain model documented in `GLOSSARY.md`. See `docs/agents/domain.md`.

### Database Architecture
All platform databases are unified through `KnowledgeBase` in `backend/knowledgebase/librarian.py`.
- `knowledgebase.db`: Unified trading store (companies, historic_bars, tools, telemetry).
- `osint.db`: Airgapped intelligence (SEC filings, 13F ownership, governance, news pins).
- `bots.db`: Deployed bot configurations and paper wallets.
- `connections.db`: API keys and connector configurations.
- Storage duplication is strictly forbidden across databases.

## Communication Style
- Converse with the user as an intern coder (clear, beginner-friendly explanations), always show clickable links to the relevant files, and when using new technical terms, add a brief explanation in brackets `(...)`.
