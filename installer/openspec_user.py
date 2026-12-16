"""User-level OpenSpec skills for `install.py --user`.

`openspec init --scope global --tools claude` writes the skills into ~/.agents/skills and
links them from ~/.claude/skills. ~/.agents is not persisted in dev containers, so the
links break on a rebuild: this copies each skill into the Claude Code config dir as a real
directory. The init runs in a throwaway directory, which is then dropped from OpenSpec's
project registry. Rerunning refreshes the skills, e.g. after an OpenSpec CLI upgrade.

The skills no mra-* skill invokes are hidden from the model (`disable-model-invocation`):
their descriptions then stay out of every session's context, and the user can still run
them by name. A skill an mra-* skill calls through the Skill tool must stay visible.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

SKILL_PREFIX = "openspec"
# Not invoked by any mra-* skill; openspec-apply-change is replaced by /mra-build.
HIDDEN_FROM_MODEL = ("openspec", "openspec-apply-change")
HIDE_LINE = "disable-model-invocation: true"


def _registry() -> Path:
    data = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(data) / "openspec" / "projects.json"


def _unregister(project: Path) -> None:
    registry = _registry()
    if not registry.is_file():
        return
    try:
        data = json.loads(registry.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    projects = data.get("projects") if isinstance(data, dict) else None
    if not isinstance(projects, list):
        return
    targets = {str(project), str(project.resolve())}
    kept = [p for p in projects if p not in targets]
    if kept != projects:
        data["projects"] = kept
        registry.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def _replace_with_copy(src: Path, dest: Path) -> None:
    if dest.is_symlink() or dest.is_file():
        dest.unlink()
    elif dest.is_dir():
        shutil.rmtree(dest)
    shutil.copytree(src, dest, symlinks=False)


def _hide_from_model(skill_md: Path) -> None:
    """Add `disable-model-invocation: true` to the skill's YAML front matter."""
    text = skill_md.read_text(encoding="utf-8")
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        skill_md.write_text(f"---\n{HIDE_LINE}\n---\n" + text, encoding="utf-8")
        return
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if end is None:
        return
    head = [ln for ln in lines[1:end] if not ln.startswith("disable-model-invocation:")]
    skill_md.write_text("".join([lines[0], *head, HIDE_LINE + "\n", *lines[end:]]),
                        encoding="utf-8")


def install_skills(claude_dir: Path) -> tuple[list[str], list[str]]:
    """Returns (notes, warnings); never raises for a missing or failing openspec."""
    if shutil.which("openspec") is None:
        return [], ["openspec not found on PATH: the OpenSpec skills were not installed at "
                    "user level; install OpenSpec and rerun install.sh --user"]
    work = Path(tempfile.mkdtemp(prefix="mra-flow-openspec-"))
    try:
        done = subprocess.run(
            # --force: the copies in the config dir are mra-flow's (real dirs, some hidden from
            # the model), not user edits; OpenSpec >= 2.4 refuses to replace them without it.
            ["openspec", "init", "--scope", "global", "--tools", "claude", "--no-animation",
             "--force", str(work)],
            cwd=work, stdin=subprocess.DEVNULL, capture_output=True, text=True)
        if done.returncode != 0:
            detail = (done.stderr or done.stdout or "").strip().splitlines()
            return [], ["`openspec init --scope global --tools claude` failed"
                        + (f": {detail[-1]}" if detail else "")
                        + "; the OpenSpec skills were not installed at user level"]
    finally:
        _unregister(work)
        shutil.rmtree(work, ignore_errors=True)

    source = Path.home() / ".agents" / "skills"
    skills = sorted(d for d in source.glob(f"{SKILL_PREFIX}*")
                    if (d / "SKILL.md").is_file()) if source.is_dir() else []
    if not skills:
        return [], [f"openspec init wrote no skills into {source}; "
                    "the OpenSpec skills were not installed at user level"]
    target = claude_dir / "skills"
    target.mkdir(parents=True, exist_ok=True)
    for skill in skills:
        _replace_with_copy(skill, target / skill.name)
        if skill.name in HIDDEN_FROM_MODEL:
            _hide_from_model(target / skill.name / "SKILL.md")
    return [f"installed {len(skills)} OpenSpec skills into {target} as real directories"], []
