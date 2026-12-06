"""WIP27 (Salem Church 2026-12-04, Marc): take the historical battle into account when there is one.

history_lines(briefing) -> the HISTORY lines of the (cached) system prompt: the curated section of history.md whose
title is in the briefing's battle name, else one line asking the model to use what it knows of the real battle as a
guide, not a script."""
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def load_notes(path=None):
    """{title (lower case): text} from history.md."""
    path = path or os.path.join(HERE, "history.md")
    try:
        with open(path, encoding="utf-8") as f:
            raw = f.read()
    except OSError:
        return {}
    notes, title, body = {}, None, []
    for line in raw.splitlines():
        if line.startswith("## "):
            if title:
                notes[title] = " ".join(" ".join(body).split())
            title, body = line[3:].strip().lower(), []
        elif title is not None:
            body.append(line)
    if title:
        notes[title] = " ".join(" ".join(body).split())
    return notes


def history_lines(briefing, notes=None, cfg=None):
    cfg = cfg or {}
    if cfg.get("enabled") is False:
        return []
    name = str((briefing or {}).get("name") or "").strip()
    if not name:
        return []
    notes = load_notes() if notes is None else notes
    low = name.lower()
    hits = [t for t in notes if t and t in low]
    if hits:
        title = max(hits, key=len)
        return [f"HISTORY ({name}; a guide, not a script: the map, the forces and the player decide)",
                "  " + notes[title]]
    return [f"HISTORY: this is the {name}. If it is a real battle you know, use what decided it (where the defender "
            "stood, when and from where each side's reinforcements came) as a guide, not a script: the map, the "
            "forces and the player decide."]
