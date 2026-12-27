# The grill file: what was decided before the proposal

Rule shared by `/mra-grill`, `/mra-propose`, `/mra-update`, `/mra-prototype`, `/mra-research`, `/mra-drift`, `/mra-hotfix` and `/mra-archive`. Goal: no outcome lives only in the conversation, so `/clear` before any phase loses nothing.

`docs/grill/<change-id>.md` at the orchestrator root, one per change, in English:

```markdown
# <change-id>

- Topic: <what is being decided, one line>
- Status: open | closed <YYYY-MM-DD>

## Decisions
- D1 (<YYYY-MM-DD>): <the choice>. Why: <the user's reason>. Binds: <repo keys>. [ADR: <path>]

## Verified facts
- F1: <fact>. Source: <`file:line`, command, URL or `docs/research/` note>

## Rejected alternatives
- R1: <alternative>, for D1. Why not: <reason>

## UI
- <route>: `preview:` line (`ui-preview.md`), with the accepted sketch as an ASCII block under it

## Open points
- O1: <question>. Needed for: <what it blocks>

## Placement
- D1 -> <artifact and section> | left out: <the user's reason>
```

## Writing

- **When:** as soon as an answer arrives, before the next question; a fact when it is verified, an open point when it appears. Never saved up for the close summary.
- **What:** every outcome that binds or informs the change, the small ones too (an API contract, a tool or version, a name, a limit, something left out of scope). An ADR or a glossary term also gets its line here, with the path, not a copy of the text.
- **Numbers are stable:** `D3` stays `D3`. An answer that changes a decision rewrites its entry, and the old choice goes to *Rejected alternatives*. An open point that gets its answer moves to *Decisions* or *Verified facts*. Leave out a section with nothing in it.
- **Name:** the slice's change id, else a kebab-case id proposed at the start. If the id changes, rename the file and its title.
- **Other writers** append with the next free numbers, creating the file (`Status: closed`) when it is missing: `/mra-prototype` its verdict (a decision, naming the note), `/mra-research` the answers a decision rests on (facts, naming the note), `/mra-drift` and an escalated `/mra-hotfix` what the next change must specify.

## Reading

- `/mra-grill` on a change that has a file resumes from it: what it settles is not asked again.
- `/mra-propose` takes decisions from this file and the documents it names, never from the conversation, and writes *Placement*: one line per `D`, plus each `F`, `R` and UI entry an artifact uses.
- `/mra-update` takes as input the entries with no *Placement* line, and adds theirs.
- `/mra-archive` moves the file to `openspec/changes/<change-id>/grill.md`, so it is archived with the change.
