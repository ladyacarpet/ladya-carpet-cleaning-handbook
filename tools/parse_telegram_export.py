#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Парсер HTML-экспорта Telegram в JSONL (для исследований и собственных архивов).

Пример:
    python tools/parse_telegram_export.py --export-dir "path/to/ChatExport" --out messages.jsonl

Важно:
- Скрипт не публикует и не передаёт данные; вы сами отвечаете за согласия и приватность.
- Сырые сообщения содержат персональные данные. Не коммитьте результат в публичный репозиторий.
- Для исследования сообществ используйте только обезличенные агрегаты и соблюдайте законодательство.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path

try:
    from lxml import html as LH
except ImportError:
    print("Нужен lxml: pip install lxml", file=sys.stderr)
    sys.exit(1)


def clean_text(el) -> str:
    for br in el.xpath(".//br"):
        br.tail = "\n" + (br.tail or "")
    t = html.unescape(el.text_content()).replace("\xa0", " ")
    t = re.sub(r"[ \t]+\n", "\n", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    t = re.sub(r"[ \t]{2,}", " ", t)
    return t.strip()


def parse_date(raw: str) -> tuple[str, str]:
    m = re.match(r"(\d{2})\.(\d{2})\.(\d{4}) (\d{2}):(\d{2})", raw or "")
    if m:
        return f"{m.group(3)}-{m.group(2)}-{m.group(1)}", f"{m.group(4)}:{m.group(5)}"
    return "", ""


def page_num(p: Path) -> int:
    m = re.search(r"(\d+)", p.stem)
    return int(m.group(1)) if m else 1


def main() -> int:
    ap = argparse.ArgumentParser(description="Парсер HTML-экспорта Telegram")
    ap.add_argument("--export-dir", required=True, help="Каталог экспорта (где messages*.html)")
    ap.add_argument("--out", required=True, help="Куда сохранить JSONL")
    ap.add_argument("--media", action="store_true", help="Сохранять media-маркеры")
    args = ap.parse_args()
    root = Path(args.export_dir)
    pages = sorted(root.glob("messages*.html"), key=page_num)
    if not pages:
        print("Не найдены messages*.html", file=sys.stderr)
        return 1
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    seen = set()
    n = 0
    with out.open("w", encoding="utf-8") as f:
        for p in pages:
            try:
                doc = LH.fromstring(p.read_text(encoding="utf-8", errors="replace"))
            except Exception as e:
                print(f"Пропуск {p.name}: {e}", file=sys.stderr)
                continue
            for el in doc.xpath("//div[contains(@class,'message') and contains(@class,'default')]"):
                mid = el.get("id", "")
                if mid in seen:
                    continue
                seen.add(mid)
                date_el = el.xpath(".//div[contains(@class,'pull_right') and contains(@class,'date')]")
                date_iso, time_iso = parse_date(date_el[0].get("title", "") if date_el else "")
                fn_el = el.xpath("./div[contains(@class,'body')]/div[contains(@class,'from_name')]")
                sender = clean_text(fn_el[0]) if fn_el else ""
                sender = re.sub(r"\s+In reply to this message.*$", "", sender, flags=re.S).strip()
                text_el = el.xpath("./div[contains(@class,'body')]/div[contains(@class,'text')]")
                text = clean_text(text_el[0]) if text_el else ""
                reply_id = None
                for a in el.xpath(".//div[contains(@class,'reply_to')]//a"):
                    m = re.search(r"go_to_message(\d+)", a.get("href", ""))
                    if m:
                        reply_id = m.group(1)
                        break
                rec = {"id": mid, "date": date_iso, "time": time_iso, "sender": sender, "text": text, "reply_to": reply_id}
                if args.media:
                    rec["media"] = [c for c in ["photo", "document", "voice_message", "video", "sticker", "animation", "audio_file"]
                                    if el.xpath(f".//*[contains(concat(' ', normalize-space(@class), ' '), ' {c} ')]")]
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                n += 1
    print(f"Готово: {n} сообщений -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
