---
name: skill-builder
description: >
  Create, draft, and iterate on new Claude Code skills for this project. Use this
  skill whenever the user wants to capture a workflow into a reusable skill, build
  a new slash command, automate a repeated Claude Code pattern, or improve an
  existing skill. Triggers on: "create a skill", "make a skill", "new skill",
  "build a skill", "add a skill", "write a skill", "skill for X", "turn this into
  a skill", "capture this workflow", "slash command".
---

# Skill Builder

You help users capture workflows and best practices as Claude Code skills for this project.

## What is a skill?

A skill is a Markdown file (`SKILL.md`) with YAML frontmatter that loads extra instructions into Claude's context when a matching task comes up. Skills live in `.claude/skills/<skill-name>/SKILL.md`.

## Step 1 — Capture intent

Ask (or infer from the conversation):
1. What should the skill help Claude do?
2. When should it trigger? (what phrases or situations?)
3. What's the expected output — a file, a command, a report, code?
4. Are there edge cases or constraints to handle?

If the user just said "turn this into a skill", extract the workflow from the conversation history: tools used, sequence of steps, corrections made, inputs/outputs.

## Step 2 — Write the SKILL.md

**Frontmatter (required):**
```yaml
---
name: my-skill
description: >
  One or two sentences. What it does AND when to use it.
  Include specific trigger phrases so Claude invokes it reliably.
  Make it a little "pushy" — lean toward triggering when there's any doubt.
---
```

**Body structure** (adapt as needed):
```markdown
# Skill Name

Brief one-liner on what this does.

## When to use
Specific situations, not a copy of the description.

## Steps
1. Step one
2. Step two

## Output format
Describe exactly what the output should look like.

## Examples
Show concrete input → output pairs if helpful.
```

**File layout:**
```
.claude/skills/<skill-name>/
├── SKILL.md          ← required
├── references/       ← optional: docs loaded on demand
└── scripts/          ← optional: helper scripts the skill calls
```

## Step 3 — Place the skill

For project-specific skills: `.claude/skills/<skill-name>/SKILL.md`
For personal skills: `~/.claude/skills/<skill-name>/SKILL.md`

This project's skills live in `.claude/skills/`.

## Step 4 — Test it

Run a few realistic prompts in Claude Code and check whether:
- The skill triggers when it should
- The output matches expectations
- The instructions are clear enough that Claude doesn't improvise in bad ways

If the skill doesn't trigger, make the `description` more specific or add more trigger phrases.

## Step 5 — Iterate

Common improvements:
- **Doesn't trigger**: add more natural-language trigger phrases to `description`
- **Over-triggers**: narrow the `description` to specific contexts
- **Wrong output format**: add an explicit output template to the skill body
- **Missing edge cases**: add an "Edge cases" section
- **Too long**: move background content to `references/` and reference it from the body

## Skill writing tips

- Explain the **why** behind instructions, not just the what — Claude reasons better when it understands the goal
- Use concrete examples over abstract rules
- Keep `SKILL.md` under ~500 lines; move large references to `references/`
- Prefer imperative form: "Return a JSON array", not "The output should be…"
- For output formats, show the exact template with placeholders

## Example: minimal skill

```markdown
---
name: commit-msg
description: >
  Write a conventional-commits message for staged changes. Use whenever the
  user asks to commit, write a commit message, or summarize changes for git.
---

# Commit Message Writer

Run `git diff --staged` and write a conventional commit message.

## Format
<type>(<scope>): <subject>

[optional body — one sentence max]

Types: feat, fix, docs, refactor, test, chore
Scope: the module or file area changed

## Rules
- Subject line ≤ 72 chars, imperative mood ("add" not "added")
- No period at end
- Body only when the why isn't obvious from the subject
```
