"""The .tekcut project file (plain JSON, UTF-8, schema version 1) and the undo/redo stack.

    {
      "format": "tekcut-project", "version": 1, "app": "TekCut 0.2.0",
      "sources":  [{"id": "s1", "path": "clips/take1.mp4", "abs_path": "C:/Videos/clips/take1.mp4"}],
      "segments": [{"id": "g1", "source": "s1", "start_s": 1.2, "end_s": 9.2, "enabled": true, "label": ""}],
      "aspect": "source", "fit": "fill", "crop_anchor": 0.4, "bar_color": "#000000",
      "preset": "lossless-copy", "snap_to_keyframes": true
    }

Paths are saved relative to the project file when possible (so a folder can move) with the absolute path as a
fallback. Keys TekCut does not know are kept on save, so a newer version's extras survive an older save.
"""
from __future__ import annotations

import copy
import json
import os
import re
import tempfile
import uuid
from dataclasses import dataclass, field
from pathlib import Path

FORMAT = "tekcut-project"
VERSION = 1
EXTENSION = ".tekcut"
# TekStudio (up to v0.1.0) saved ".tekstudio" files with this format name. They still open; saving writes ".tekcut".
LEGACY_EXTENSION = ".tekstudio"
LEGACY_FORMAT = "tekstudio-project"
ASPECTS = ("source", "16:9", "9:16", "1:1", "4:5")
FITS = ("fill", "blur_bg", "bars")
DEFAULT_ANCHOR = 0.4
DEFAULT_PRESET = "lossless-copy"
MIN_SEGMENT_S = 0.04
_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


class ProjectError(ValueError):
    pass


def _new_id(prefix: str) -> str:
    return f"{prefix}{uuid.uuid4().hex[:8]}"


@dataclass
class Source:
    id: str
    path: str                      # absolute path in memory

    def to_dict(self, base: Path | None) -> dict:
        d = {"id": self.id, "path": self.path, "abs_path": self.path}
        if base is not None:
            try:
                d["path"] = os.path.relpath(self.path, base).replace("\\", "/")
            except ValueError:     # another drive on Windows
                pass
        return d


@dataclass
class Segment:
    id: str
    source: str
    start_s: float
    end_s: float
    enabled: bool = True
    label: str = ""

    @property
    def duration(self) -> float:
        return max(0.0, self.end_s - self.start_s)

    def to_dict(self) -> dict:
        return {"id": self.id, "source": self.source, "start_s": round(self.start_s, 6), "end_s": round(self.end_s, 6),
                "enabled": self.enabled, "label": self.label}


@dataclass
class Project:
    sources: list = field(default_factory=list)    # list[Source]
    segments: list = field(default_factory=list)   # list[Segment]
    aspect: str = "source"
    fit: str = "fill"
    crop_anchor: float = DEFAULT_ANCHOR
    bar_color: str = "#000000"
    preset: str = DEFAULT_PRESET
    snap_to_keyframes: bool = True
    extra: dict = field(default_factory=dict)      # unknown keys, kept on save
    path: str = ""                                 # where it was loaded from / saved to

    # ---- building -------------------------------------------------------------------------------
    @classmethod
    def for_media(cls, media_path: str, duration_s: float) -> "Project":
        p = cls()
        src = p.add_source(media_path)
        if duration_s > 0:
            p.segments.append(Segment(_new_id("g"), src.id, 0.0, float(duration_s)))
        return p

    def add_source(self, media_path: str) -> Source:
        ap = os.path.abspath(media_path)
        for s in self.sources:
            if os.path.normcase(s.path) == os.path.normcase(ap):
                return s
        s = Source(f"s{len(self.sources) + 1}", ap)
        self.sources.append(s)
        return s

    def source(self, sid: str) -> Source:
        for s in self.sources:
            if s.id == sid:
                return s
        raise ProjectError(f"Unknown source {sid!r}")

    @property
    def enabled_segments(self) -> list:
        return [s for s in self.segments if s.enabled and s.duration > 0]

    @property
    def total_duration(self) -> float:
        return sum(s.duration for s in self.enabled_segments)

    def segment(self, gid: str) -> Segment:
        for s in self.segments:
            if s.id == gid:
                return s
        raise ProjectError(f"Unknown segment {gid!r}")

    def index_of(self, gid: str) -> int:
        return next(i for i, s in enumerate(self.segments) if s.id == gid)

    def segment_at(self, t: float, source: str | None = None) -> Segment | None:
        """The segment whose range covers time t of the source (first match)."""
        for s in self.segments:
            if (source is None or s.source == source) and s.start_s <= t < s.end_s:
                return s
        return None

    # ---- editing (each returns the segment it touched) ---------------------------------------------
    def split_at(self, t: float, source: str | None = None) -> tuple[Segment, Segment] | None:
        seg = self.segment_at(t, source)
        if seg is None or t - seg.start_s < MIN_SEGMENT_S or seg.end_s - t < MIN_SEGMENT_S:
            return None
        right = Segment(_new_id("g"), seg.source, t, seg.end_s, seg.enabled, seg.label)
        seg.end_s = t
        self.segments.insert(self.index_of(seg.id) + 1, right)
        return seg, right

    def set_in(self, gid: str, t: float) -> Segment:
        seg = self.segment(gid)
        if t > seg.end_s - MIN_SEGMENT_S:
            raise ProjectError("Mark In must be before Mark Out.")
        seg.start_s = max(0.0, t)
        return seg

    def set_out(self, gid: str, t: float) -> Segment:
        seg = self.segment(gid)
        if t < seg.start_s + MIN_SEGMENT_S:
            raise ProjectError("Mark Out must be after Mark In.")
        seg.end_s = t
        return seg

    def move(self, gid: str, delta: int) -> bool:
        i = self.index_of(gid)
        j = i + delta
        if not 0 <= j < len(self.segments):
            return False
        self.segments[i], self.segments[j] = self.segments[j], self.segments[i]
        return True

    def remove(self, gid: str) -> Segment:
        seg = self.segment(gid)
        self.segments.remove(seg)
        return seg

    def toggle(self, gid: str, on: bool | None = None) -> Segment:
        seg = self.segment(gid)
        seg.enabled = (not seg.enabled) if on is None else bool(on)
        return seg

    # ---- validation ------------------------------------------------------------------------------
    def validate(self) -> None:
        if self.aspect not in ASPECTS:
            raise ProjectError(f"Unknown aspect ratio {self.aspect!r}")
        if self.fit not in FITS:
            raise ProjectError(f"Unknown fit mode {self.fit!r}")
        if not 0.0 <= self.crop_anchor <= 1.0:
            raise ProjectError("Crop position must be between 0 and 1")
        if not _HEX.match(self.bar_color):
            raise ProjectError(f"Bar colour must look like #000000, not {self.bar_color!r}")
        ids = {s.id for s in self.sources}
        for g in self.segments:
            if g.source not in ids:
                raise ProjectError(f"Segment {g.id} points at a missing source")
            if g.start_s < 0 or g.end_s <= g.start_s:
                raise ProjectError(f"Segment {g.id} has its end before its start")

    # ---- snapshot for undo/redo -----------------------------------------------------------------
    def snapshot(self) -> dict:
        return self.to_dict(base=None)

    def restore(self, snap: dict) -> None:
        other = Project.from_dict(snap, base=None)
        other.path = self.path
        self.__dict__.update(other.__dict__)

    # ---- (de)serialising --------------------------------------------------------------------------
    def to_dict(self, base: Path | None = None) -> dict:
        from .. import APP_NAME, APP_VERSION
        d = copy.deepcopy(self.extra)
        d.update({"format": FORMAT, "version": VERSION, "app": f"{APP_NAME} {APP_VERSION}",
                  "sources": [s.to_dict(base) for s in self.sources],
                  "segments": [g.to_dict() for g in self.segments],
                  "aspect": self.aspect, "fit": self.fit, "crop_anchor": round(float(self.crop_anchor), 4),
                  "bar_color": self.bar_color, "preset": self.preset, "snap_to_keyframes": self.snap_to_keyframes})
        return d

    @classmethod
    def from_dict(cls, data: dict, base: Path | None = None) -> "Project":
        if not isinstance(data, dict) or data.get("format") not in (FORMAT, LEGACY_FORMAT):
            raise ProjectError("This is not a TekCut project file.")
        ver = data.get("version")
        if not isinstance(ver, int) or ver < 1:
            raise ProjectError("The project file has no valid version number.")
        if ver > VERSION:
            raise ProjectError(f"This project was made by a newer TekCut (format {ver}); please update.")
        known = {"format", "version", "app", "sources", "segments", "aspect", "fit", "crop_anchor", "bar_color",
                 "preset", "snap_to_keyframes"}
        p = cls(extra={k: v for k, v in data.items() if k not in known})
        for s in data.get("sources") or []:
            rel, ab = str(s.get("path") or ""), str(s.get("abs_path") or "")
            path = ab
            if base is not None and rel and not os.path.isabs(rel):
                cand = os.path.normpath(os.path.join(base, rel))
                if os.path.exists(cand) or not ab:
                    path = cand
            elif rel and os.path.isabs(rel):
                path = rel
            p.sources.append(Source(str(s.get("id")), path or rel))
        for g in data.get("segments") or []:
            try:
                p.segments.append(Segment(str(g["id"]), str(g["source"]), float(g["start_s"]), float(g["end_s"]),
                                          bool(g.get("enabled", True)), str(g.get("label", ""))))
            except (KeyError, TypeError, ValueError) as exc:
                raise ProjectError(f"A segment in the project is damaged: {g!r}") from exc
        p.aspect = str(data.get("aspect", "source"))
        p.fit = str(data.get("fit", "fill"))
        try:
            p.crop_anchor = float(data.get("crop_anchor", DEFAULT_ANCHOR))
        except (TypeError, ValueError):
            p.crop_anchor = DEFAULT_ANCHOR
        p.bar_color = str(data.get("bar_color", "#000000"))
        p.preset = str(data.get("preset", DEFAULT_PRESET))
        p.snap_to_keyframes = bool(data.get("snap_to_keyframes", True))
        p.validate()
        return p

    def save(self, path: str | os.PathLike) -> Path:
        """Atomic: written to a temp file in the same folder, then os.replace()d over the target."""
        path = Path(path)
        if path.suffix.lower() != EXTENSION:
            path = path.with_suffix(EXTENSION)
        self.validate()
        path.parent.mkdir(parents=True, exist_ok=True)
        data = self.to_dict(base=path.parent.resolve())
        fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.stem}-", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(data, fh, indent=2, ensure_ascii=False)
                fh.write("\n")
            os.replace(tmp, path)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
        self.path = str(path)
        return path

    @classmethod
    def load(cls, path: str | os.PathLike) -> "Project":
        path = Path(path)
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except OSError as exc:
            raise ProjectError(f"Could not open {path.name}: {exc.strerror or exc}") from exc
        except ValueError as exc:
            raise ProjectError(f"{path.name} is not valid JSON.") from exc
        p = cls.from_dict(data, base=path.parent.resolve())
        p.path = str(path)
        return p


class UndoStack:
    """Snapshot undo/redo. Call checkpoint(current_snapshot) BEFORE each change."""

    def __init__(self, limit: int = 200):
        self.limit = limit
        self._undo: list[dict] = []
        self._redo: list[dict] = []

    def checkpoint(self, snap: dict) -> None:
        if self._undo and self._undo[-1] == snap:
            return
        self._undo.append(copy.deepcopy(snap))
        if len(self._undo) > self.limit:
            self._undo.pop(0)
        self._redo.clear()

    def undo(self, current: dict) -> dict | None:
        if not self._undo:
            return None
        self._redo.append(copy.deepcopy(current))
        return self._undo.pop()

    def redo(self, current: dict) -> dict | None:
        if not self._redo:
            return None
        self._undo.append(copy.deepcopy(current))
        return self._redo.pop()

    @property
    def can_undo(self) -> bool:
        return bool(self._undo)

    @property
    def can_redo(self) -> bool:
        return bool(self._redo)

    def clear(self) -> None:
        self._undo.clear()
        self._redo.clear()
