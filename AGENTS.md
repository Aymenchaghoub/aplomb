## Agent skills

### Issue tracker

Issues and specs live as GitHub issues in `Aymenchaghoub/arxiv-rag-research-assistant` (public repo). See `docs/agents/issue-tracker.md`.

### Triage labels

The five default labels: `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: `GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.

## Project rules

- Never push, publish or deploy without explicit approval.
- Never present synthetic or unverified results as measurements.
- Read docs/audit/ and docs/design/ before proposing product or architecture changes.

## Commits

- Local commits are allowed on working branches, never on main.
- Before each commit: check the branch, run the relevant checks, review the staged diff for secrets, personal data and local paths.
- Stage files by name. Never use `git add .` or `git add -A`.
- One logical change per commit, Conventional Commits in English.
- Use the repository's configured noreply address. No Co-Authored-By or tool attribution.
- Never commit failing work as done. State what fails.
- Never push, merge, tag, rewrite history or force anything without explicit approval.
