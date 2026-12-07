import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

STORAGE_CATEGORIES = ("avatars", "videos", "frames", "products", "images")


@dataclass(frozen=True)
class StoredFile:
    key: str
    category: str
    owner_id: uuid.UUID | None
    size_bytes: int
    modified_at: datetime


@dataclass
class OwnerUsage:
    size_bytes: int = 0
    file_count: int = 0
    by_category: dict[str, int] = field(default_factory=dict)


@dataclass
class StorageInventory:
    files: list[StoredFile]
    total_bytes: int
    by_owner: dict[uuid.UUID, OwnerUsage]


def _parse_key(root: Path, path: Path) -> tuple[str, str, uuid.UUID | None] | None:
    try:
        rel = path.relative_to(root)
    except ValueError:
        return None
    parts = rel.parts
    key = "/".join(parts)
    category = parts[0] if len(parts) >= 2 else "other"
    owner_id: uuid.UUID | None = None
    if category in STORAGE_CATEGORIES and len(parts) >= 3:
        try:
            owner_id = uuid.UUID(parts[1])
        except ValueError:
            owner_id = None
    return key, category, owner_id


def scan_storage(root: Path) -> StorageInventory:
    root = root.resolve()
    files: list[StoredFile] = []
    by_owner: dict[uuid.UUID, OwnerUsage] = {}
    total = 0

    if not root.is_dir():
        return StorageInventory(files=[], total_bytes=0, by_owner={})

    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames[:] = [
            name
            for name in dirnames
            if not os.path.islink(os.path.join(dirpath, name))
        ]
        for name in filenames:
            path = Path(dirpath) / name
            if path.is_symlink():
                continue
            try:
                stat = path.stat()
                parsed = _parse_key(root, path)
            except OSError:
                continue
            if parsed is None:
                continue
            key, category, owner_id = parsed
            modified = datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc)
            stored = StoredFile(
                key=key,
                category=category,
                owner_id=owner_id,
                size_bytes=stat.st_size,
                modified_at=modified,
            )
            files.append(stored)
            total += stat.st_size
            if owner_id is not None:
                usage = by_owner.setdefault(owner_id, OwnerUsage())
                usage.size_bytes += stat.st_size
                usage.file_count += 1
                usage.by_category[category] = (
                    usage.by_category.get(category, 0) + stat.st_size
                )

    return StorageInventory(files=files, total_bytes=total, by_owner=by_owner)


def owner_storage_bytes(root: Path, owner_id: uuid.UUID) -> int:
    """Fast disk usage for one owner, used to enforce upload limits."""
    root = root.resolve()
    total = 0
    for category in STORAGE_CATEGORIES:
        category_dir = root / category / str(owner_id)
        if not category_dir.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(
            category_dir, followlinks=False
        ):
            dirnames[:] = [
                name
                for name in dirnames
                if not os.path.islink(os.path.join(dirpath, name))
            ]
            for name in filenames:
                path = Path(dirpath) / name
                if path.is_symlink():
                    continue
                try:
                    total += path.stat().st_size
                except OSError:
                    continue
    return total


def eligible_orphans(
    inventory: StorageInventory,
    referenced_keys: set[str],
    min_age_minutes: int,
    now: datetime | None = None,
) -> list[StoredFile]:
    current = now or datetime.now(timezone.utc)
    cutoff = current - timedelta(minutes=max(0, min_age_minutes))
    return [
        file
        for file in inventory.files
        if file.key not in referenced_keys and file.modified_at <= cutoff
    ]
