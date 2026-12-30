
import re
import unicodedata
from dataclasses import dataclass


@dataclass
class TrackMetadata:
    title: str
    artist: str
    album: str = ""
    duration: int = 0
    source: str = ""


def clean_text(value: str, limit: int = 150) -> str:
    value = unicodedata.normalize("NFKC", str(value or ""))

    value = re.sub(r"[\x00-\x1f\x7f]", "", value)
    value = re.sub(r'[\\/:*?"<>|]', "", value)
    value = re.sub(r"\s+", " ", value).strip()

    return value[:limit]


def normalize_metadata(data: dict) -> TrackMetadata:
    return TrackMetadata(
        title=clean_text(data.get("title") or "Unknown Track"),
        artist=clean_text(data.get("artist") or "Unknown Artist"),
        album=clean_text(data.get("album") or ""),
        duration=max(0, int(data.get("duration") or 0)),
        source=clean_text(data.get("source") or ""),
    )


def build_filename(metadata: TrackMetadata) -> str:
    title = clean_text(metadata.title)
    artist = clean_text(metadata.artist)

    return f"{artist} - {title}.mp3"


def metadata_caption(metadata: TrackMetadata) -> str:
    lines = [
        f"🎵 {metadata.title}",
        f"👤 {metadata.artist}",
    ]

    if metadata.album:
        lines.append(f"💿 {metadata.album}")

    if metadata.duration:
        minutes, seconds = divmod(metadata.duration, 60)
        lines.append(f"⏱ {minutes}:{seconds:02d}")

    lines.append("\nPowered by SHION CORE")

    return "\n".join(lines)
