# AGENTS.md

Instructions, guidelines, and execution standards for autonomous agents working in this repository.

## Engineering Principles (Karpathy Discipline)
- **Minimal Diff Principle**: Every mutated line is a potential bug vector. Keep diffs tight and focused.
- **Preserve Surrounding Context**: Retain comments, docstrings, type hints, and existing signatures.
- **Respect Patterns**: Adhere to established error handling, schema models, and naming styles.
- **Empirical Verification**: Never declare work complete without executing `test-all.bat` (Security Lint, OSINT Isolation, System Tests, Vitest).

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
