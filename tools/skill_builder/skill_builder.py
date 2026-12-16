#!/usr/bin/env python3
"""
Skill Builder — interactive CLI wizard for creating Claude Code skills (SKILL.md files).

Usage:
    python skill_builder.py                   # interactive wizard
    python skill_builder.py --name my-skill   # pre-fill name
    python skill_builder.py --output ./out    # write to custom directory
"""

import argparse
import os
import sys
import textwrap
from pathlib import Path
from datetime import datetime

# ─── helpers ────────────────────────────────────────────────────────────────

def ask(prompt: str, default: str = "", required: bool = False) -> str:
    suffix = f" [{default}]" if default else (" (required)" if required else "")
    while True:
        value = input(f"{prompt}{suffix}: ").strip()
        if not value and default:
            return default
        if not value and required:
            print("  This field is required.")
            continue
        return value

def ask_multiline(prompt: str) -> str:
    print(f"{prompt} (enter blank line to finish):")
    lines = []
    while True:
        line = input("  > ")
        if not line:
            break
        lines.append(line)
    return "\n".join(lines)

def ask_list(prompt: str, hint: str = "") -> list[str]:
    if hint:
        print(f"  Hint: {hint}")
    print(f"{prompt} (comma-separated, or blank to skip):")
    raw = input("  > ").strip()
    if not raw:
        return []
    return [item.strip() for item in raw.split(",") if item.strip()]

def ask_choice(prompt: str, choices: list[str]) -> str:
    print(f"\n{prompt}")
    for i, c in enumerate(choices, 1):
        print(f"  {i}. {c}")
    while True:
        raw = input("Choice [1]: ").strip()
        if not raw:
            return choices[0]
        try:
            idx = int(raw) - 1
            if 0 <= idx < len(choices):
                return choices[idx]
        except ValueError:
            pass
        print("  Invalid choice.")

def section_divider(title: str) -> str:
    return f"\n{'─' * 60}\n{title}\n{'─' * 60}"

# ─── templates ──────────────────────────────────────────────────────────────

SKILL_TEMPLATE = """\
---
name: {name}
description: {description}
---

# {title}

{overview}
{trigger_section}
{steps_section}
{examples_section}
{references_section}
{notes_section}
"""

TRIGGER_TEMPLATE = """\
## When to Use

Invoke this skill when:
{trigger_bullets}
"""

STEPS_TEMPLATE = """\
## Steps

{steps}
"""

EXAMPLES_TEMPLATE = """\
## Examples

{examples}
"""

REFERENCES_TEMPLATE = """\
## References

{refs}
"""

NOTES_TEMPLATE = """\
## Notes

{notes}
"""

# ─── interview ───────────────────────────────────────────────────────────────

def run_interview(args: argparse.Namespace) -> dict:
    print(section_divider("Skill Builder — Step 1: Identity"))

    name = args.name or ask(
        "Skill name (kebab-case, e.g. 'code-review')",
        required=True,
    )
    name = name.lower().replace(" ", "-")

    title = ask(
        "Human-readable title",
        default=" ".join(w.capitalize() for w in name.split("-")),
    )

    print(section_divider("Step 2: Description (shown to Claude to decide when to load)"))
    print("  Tip: Be explicit about triggers. e.g. 'Use whenever the user asks to review code'")
    description = ask("One-paragraph description", required=True)

    print(section_divider("Step 3: Overview (body of SKILL.md)"))
    overview = ask_multiline("What does this skill do? (brief overview)")

    print(section_divider("Step 4: Trigger keywords / phrases"))
    triggers = ask_list(
        "What user phrases should trigger this skill?",
        hint="e.g. 'review code, check PR, audit changes'",
    )

    print(section_divider("Step 5: Steps / Process"))
    print("  Describe each step the model should follow.")
    steps = []
    while True:
        step_num = len(steps) + 1
        step = ask(f"Step {step_num} (blank to finish)")
        if not step:
            break
        steps.append(step)

    print(section_divider("Step 6: Examples (optional)"))
    examples_raw = ask_multiline(
        "Provide example inputs/outputs or scenarios (optional)"
    )

    print(section_divider("Step 7: References (optional)"))
    refs = ask_list(
        "Files or URLs to reference",
        hint="e.g. 'references/style-guide.md, https://docs.example.com'",
    )

    print(section_divider("Step 8: Notes / Caveats (optional)"))
    notes = ask_multiline("Any caveats, edge-cases, or notes (optional)")

    print(section_divider("Step 9: Output location"))
    if args.output:
        output_dir = Path(args.output)
    else:
        default_out = Path.home() / ".claude" / "skills" / name
        raw = ask("Output directory", default=str(default_out))
        output_dir = Path(raw)

    return {
        "name": name,
        "title": title,
        "description": description,
        "overview": overview,
        "triggers": triggers,
        "steps": steps,
        "examples_raw": examples_raw,
        "refs": refs,
        "notes": notes,
        "output_dir": output_dir,
    }

# ─── rendering ───────────────────────────────────────────────────────────────

def render_skill(data: dict) -> str:
    trigger_section = ""
    if data["triggers"]:
        bullets = "\n".join(f"- {t}" for t in data["triggers"])
        trigger_section = TRIGGER_TEMPLATE.format(trigger_bullets=bullets)

    steps_section = ""
    if data["steps"]:
        numbered = "\n".join(f"{i}. {s}" for i, s in enumerate(data["steps"], 1))
        steps_section = STEPS_TEMPLATE.format(steps=numbered)

    examples_section = ""
    if data["examples_raw"].strip():
        examples_section = EXAMPLES_TEMPLATE.format(examples=data["examples_raw"])

    references_section = ""
    if data["refs"]:
        ref_items = "\n".join(f"- {r}" for r in data["refs"])
        references_section = REFERENCES_TEMPLATE.format(refs=ref_items)

    notes_section = ""
    if data["notes"].strip():
        notes_section = NOTES_TEMPLATE.format(notes=data["notes"])

    return SKILL_TEMPLATE.format(
        name=data["name"],
        title=data["title"],
        description=data["description"],
        overview=data["overview"],
        trigger_section=trigger_section,
        steps_section=steps_section,
        examples_section=examples_section,
        references_section=references_section,
        notes_section=notes_section,
    ).strip() + "\n"

# ─── writing ─────────────────────────────────────────────────────────────────

def write_skill(data: dict, content: str) -> Path:
    out_dir: Path = data["output_dir"]
    out_dir.mkdir(parents=True, exist_ok=True)

    skill_file = out_dir / "SKILL.md"
    skill_file.write_text(content)

    # Create skeleton sub-directories
    for sub in ("scripts", "references", "assets"):
        (out_dir / sub).mkdir(exist_ok=True)

    return skill_file

# ─── main ────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Interactive wizard for creating Claude Code SKILL.md files"
    )
    parser.add_argument("--name", help="Skill name (kebab-case)")
    parser.add_argument("--output", help="Output directory")
    parser.add_argument("--preview", action="store_true", help="Print rendered SKILL.md without writing")
    args = parser.parse_args()

    print("\n╔══════════════════════════════════════╗")
    print("║      Claude Code Skill Builder       ║")
    print("╚══════════════════════════════════════╝\n")

    try:
        data = run_interview(args)
    except KeyboardInterrupt:
        print("\n\nAborted.")
        sys.exit(1)

    content = render_skill(data)

    if args.preview:
        print(section_divider("Preview — SKILL.md"))
        print(content)
        return

    print(section_divider("Preview"))
    print(content)

    confirm = input("\nWrite this skill? [Y/n]: ").strip().lower()
    if confirm and confirm != "y":
        print("Cancelled.")
        sys.exit(0)

    skill_file = write_skill(data, content)
    print(f"\n✓ Skill written to: {skill_file}")
    print(f"  Directory structure created under: {data['output_dir']}")
    print("\nTo use this skill, make sure its directory is in your ~/.claude/skills/ path.")

if __name__ == "__main__":
    main()
