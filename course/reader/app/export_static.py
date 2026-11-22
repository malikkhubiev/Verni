"""Собрать полный статический снимок ридера (как будто FastAPI отдал сайт)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from .paths import PUBLISH_DIR, STATIC_DIR

_ASSET_VER = "block-gap-fixed"
_STATIC_BOOT = "window.__READER_STATIC__=true;"


def _rewrite_index(src: Path) -> str:
    html = src.read_text(encoding="utf-8")
    html = html.replace(
        '<title>Верни себе себя — редактор курса</title>',
        '<title>Верни себе себя</title>',
    )
    html = html.replace(
        '<p class="brand-sub">14 дней · редактор курса</p>',
        '<p class="brand-sub">14 дней · курс</p>',
    )
    html = html.replace(f'href="/static/styles.css?v={_ASSET_VER}"', f'href="static/styles.css?v={_ASSET_VER}"')
    html = html.replace(f'src="/static/app.js?v={_ASSET_VER}"', f'src="static/app.js?v={_ASSET_VER}"')
    if "__READER_STATIC__" not in html:
        html = html.replace(
            "<head>",
            f"<head>\n  <script>{_STATIC_BOOT}</script>",
            1,
        )
    # Убрать кнопки редактирования из шапки не нужно — JS сам скрывает тулбары.
    return html


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def export_static(dest: Path | None = None) -> Path:
    """Пересобрать `dest` как готовый статический сайт с data/*.json."""
    # Lazy import: service ↔ publish ↔ export_static
    from .service import service

    out = Path(dest) if dest is not None else PUBLISH_DIR
    out.mkdir(parents=True, exist_ok=True)

    service.migrate()
    course = service.get_course()
    philosophy = service.get_philosophy()

    # Сохраняем .git и README репозитория публикации.
    keep_names = {".git", ".gitignore", "README.md", "CNAME", ".nojekyll"}
    for child in list(out.iterdir()):
        if child.name in keep_names:
            continue
        if child.is_dir():
            shutil.rmtree(child)
        else:
            child.unlink()

    static_out = out / "static"
    static_out.mkdir(parents=True, exist_ok=True)
    for name in ("styles.css", "app.js"):
        shutil.copy2(STATIC_DIR / name, static_out / name)

    (out / "index.html").write_text(_rewrite_index(STATIC_DIR / "index.html"), encoding="utf-8", newline="\n")
    _write_json(out / "data" / "course.json", course)
    _write_json(out / "data" / "philosophy.json", philosophy)

    # GitHub Pages: не гонять через Jekyll
    (out / ".nojekyll").write_text("", encoding="utf-8")

    readme = out / "README.md"
    if not readme.exists():
        readme.write_text(
            "# Верни себе себя\n\n"
            "Статический снимок курса. Обновляется автоматически из редактора `reader/`.\n\n"
            "Для GitHub Pages: Settings → Pages → Deploy from branch `main` / root.\n",
            encoding="utf-8",
            newline="\n",
        )

    return out
