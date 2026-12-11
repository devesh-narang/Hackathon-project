# OxCode: how commits are made and attributed

Hackathon rule: our commits go through the **OxCode VS Code extension**. This file records what it does, so the humans and every agent handle it the same way.

## What OxCode adds to a commit

Observed with `git log --format=full` on the first commit, `b3fe893` ("chore: add project setup, agent rules, license and docs"):

- **Author and Committer** are the human's own git identity (`devesh-narang`). OxCode does not change them.
- **One trailer is added to the message:**

  ```
  Co-authored-by: OxCode <348304377+oxcode-agent@users.noreply.github.com>
  ```

The trailer is the only visible mark. Nothing else in the commit identifies OxCode. GitHub should show OxCode as a co-author on the commit because of that trailer, but we have not asked the organisers what the panel actually checks.

## Rules

1. **Humans commit through OxCode in VS Code.** Agents (Claude Code, Antigravity, Codex, Copilot) never run `git commit` or `git push`. When a task is done they run `git add`, print a suggested commit message and stop.
2. **Never squash-merge a PR.** Squashing writes a new commit and can drop the `Co-authored-by` trailer. Use a regular merge commit.
3. **Never force-push or rewrite history** on `main` (same reason; see AGENTS.md rules 9 to 11).
4. **Check every commit.** After committing, run `git log --format=full -1` and confirm the trailer is there. If it is missing, tell the other human before pushing.
5. If OxCode starts costing real time, both humans agree before dropping it. Its prize is smaller than Adaption's.

## The `.oxcode-memory/` folder

OxCode keeps a small local memory folder at the repo root:

- `.gitignore` containing a single `*`, so the folder ignores itself.
- `brain.md`, an index of notes.
- `memories/*.md`, one note per commit session. The one we have records the commit message, the hash, the files committed and the git commands that were run.

Git does not track it: it does not appear in `git ls-files` or `git status` (only in `git status --ignored`). It holds no secrets. We leave it alone: do not delete it, and do not add it to the repo's `.gitignore` or commit it.
