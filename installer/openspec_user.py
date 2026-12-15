"""User-level OpenSpec skills for `install.py --user`.

`openspec init --scope global --tools claude` writes the skills into ~/.agents/skills and
links them from ~/.claude/skills. ~/.agents is not persisted in dev containers, so the
links break on a rebuild: this copies each skill into the Claude Code config dir as a real
directory. The init runs in a throwaway directory, which is then dropped from OpenSpec's
project registry. Rerunning refreshes the skills, e.g. after an OpenSpec CLI upgrade.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

SKILL_PREFIX = "openspec"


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


def install_skills(claude_dir: Path) -> tuple[list[str], list[str]]:
    """Returns (notes, warnings); never raises for a missing or failing openspec."""
    if shutil.which("openspec") is None:
        return [], ["openspec not found on PATH: the OpenSpec skills were not installed at "
                    "user level; install OpenSpec and rerun install.sh --user"]
    work = Path(tempfile.mkdtemp(prefix="mra-flow-openspec-"))
    try:
        done = subprocess.run(
            ["openspec", "init", "--scope", "global", "--tools", "claude", "--no-animation",
             str(work)],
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
    return [f"installed {len(skills)} OpenSpec skills into {target} as real directories"], []
