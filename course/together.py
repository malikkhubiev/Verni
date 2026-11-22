from pathlib import Path

parts = []
for i in range(1, 8):
    file = Path(f"День {i}.md")
    if file.exists():
        parts.append(file.read_text(encoding="utf-8"))
    else:
        print(f"Нет файла: {file}")

Path("index.html").write_text("\n\n".join(parts), encoding="utf-8")
print("Готово: index.html")