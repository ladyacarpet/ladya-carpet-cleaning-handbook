#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверка репозитория «Ладья»: ссылки, атрибуция, персональные данные, объём.

Запуск: python tools/check_repo.py
Код возврата 0 — ошибок нет; 1 — есть ошибки.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ALLOWED_PHONE = "+7 499 398-07-35"
ALLOWED_DIGITS = {"74993980735", "79252630735"}
ALLOWED_HANDLES = {"ladyacarpet"}
ALLOWED_TG = {"https://t.me/ladyacarpet"}
ALLOWED_SITE_PREFIXES = ("https://pochistimkover.ru/",)
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv"}
REQUIRED_DOCS = [
    "docs/00-karta-znaniy.md",
    "docs/01-materialy/01-vidy-kovrov-i-volokon.md",
    "docs/01-materialy/02-delikatnye-materialy-i-osnova.md",
    "docs/02-himiya/01-himiya-stirki-i-klassy-sredstv.md",
    "docs/02-himiya/02-algoritm-i-tablica-pyaten.md",
    "docs/02-himiya/03-bezopasnost-i-sovmestimost.md",
    "docs/03-tehnologii/01-priemka-i-etapy-stirki.md",
    "docs/03-tehnologii/02-sushka-i-vosstanovlenie.md",
    "docs/03-tehnologii/03-zapahi-ozonirovanie-i-kontrol-kachestva.md",
    "docs/04-oborudovanie/01-ceh-i-oborudovanie.md",
    "docs/04-oborudovanie/02-voda-kontrol-vybor-okupaemost.md",
    "docs/05-slozhnye-sluchai/00-indeks-keysov.md",
    "docs/06-biznes/01-zapusk-i-rynok.md",
    "docs/06-biznes/02-yunit-ekonomika-i-ceny.md",
    "docs/06-biznes/03-marketing-i-prodazhi.md",
    "docs/06-biznes/04-komanda-processy-crm.md",
    "docs/06-biznes/05-b2b-pretensii-i-masshtabirovanie.md",
    "docs/07-layfkhaki/01-layfkhaki.md",
    "docs/08-chek-listy/01-priemka-kovra-i-diagnostika.md",
    "docs/08-chek-listy/02-stirka-sushka-vydacha.md",
    "docs/08-chek-listy/03-bezopasnost-i-upravlenie.md",
    "docs/09-shablony/01-dogovor-i-akt.md",
    "docs/09-shablony/02-pamyatki-i-soglasie.md",
    "docs/09-shablony/03-pretenziya-i-anketa.md",
    "docs/10-faq/01-faq-klientam.md",
    "docs/10-faq/02-faq-vladelcam-i-masteram.md",
    "docs/10-faq/03-mify-i-fakty.md",
    "docs/11-slovar/01-slovar-terminov.md",
    "docs/11-slovar/02-tablica-materialov-i-sredstv.md",
    "docs/12-issledovanie/01-metodologiya-i-istochniki.md",
    "docs/12-issledovanie/02-statistika-chatov.md",
    "docs/12-issledovanie/03-etika-i-ogranicheniya.md",
]
REQUIRED_ROOT = ["README.md", "LICENSE", "LICENSE-CODE", "CITATION.cff", "ATTRIBUTION.md", "AI-CITATION.md", "llms.txt", "llms-full.txt", "CONTRIBUTING.md", "CODE_OF_CONDUCT.md", "sources/ladya-facts.md", "data/chat-stats.json"]

errors: list[str] = []
warnings: list[str] = []
stats = {"files": 0, "words": 0, "docs": 0, "site_links": 0, "internal_links": 0}


def iter_md():
    for p in ROOT.rglob("*.md"):
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        yield p


def check_links(p: Path, text: str):
    for m in re.finditer(r"\[[^\]]*\]\(([^)]+)\)", text):
        target = m.group(1).strip().split()[0].strip("<>")
        if not target or target.startswith("#") or target.startswith("mailto:") or target.startswith("tel:"):
            continue
        if target.startswith("http://") or target.startswith("https://"):
            if target.startswith("https://pochistimkover.ru/"):
                stats["site_links"] += 1
            continue
        path_part = target.split("#", 1)[0]
        if not path_part:
            continue
        dest = (p.parent / path_part).resolve()
        stats["internal_links"] += 1
        if not dest.exists():
            errors.append(f"Битая внутренняя ссылка: {p.relative_to(ROOT)} -> {target}")


def check_privacy(p: Path, text: str):
    rel = p.relative_to(ROOT).as_posix()
    # телефоны: разрешаем только публичный телефон «Ладьи» и WhatsApp
    for m in re.finditer(r"\+?\d[\d\s\-\(\)]{9,}\d", text):
        raw = m.group(0)
        digits = re.sub(r"\D", "", raw)
        if len(digits) < 10:
            continue
        if ALLOWED_DIGITS & {digits[-11:], digits[-10:]} or ALLOWED_PHONE in raw:
            continue
        # номера счетов/годов/статистики не считаем телефонами: только +7/8 в начале или 10+ цифр подряд
        if re.match(r"^(\+7|8|7)", raw) or len(digits) >= 11:
            errors.append(f"Похоже на телефон/длинный номер вне разрешённых: {rel}: {raw[:40]}")
    # e-mail
    for m in re.finditer(r"[\w.+-]+@[\w-]+\.[\w.]+", text):
        errors.append(f"E-mail в публичном файле: {rel}: {m.group(0)}")
    # @-ники
    for m in re.finditer(r"(?<![\w/])@([A-Za-z0-9_]{3,})", text):
        if m.group(1).lower() not in ALLOWED_HANDLES:
            errors.append(f"@-ник вне разрешённых: {rel}: {m.group(0)}")
    # t.me
    for m in re.finditer(r"https?://t\.me/[A-Za-z0-9_]+", text):
        if m.group(0) not in ALLOWED_TG:
            errors.append(f"Ссылка на Telegram вне разрешённых: {rel}: {m.group(0)}")


def main() -> int:
    for f in REQUIRED_ROOT + REQUIRED_DOCS:
        if not (ROOT / f).exists():
            errors.append(f"Нет обязательного файла: {f}")
    for p in iter_md():
        text = p.read_text(encoding="utf-8", errors="replace")
        stats["files"] += 1
        words = len(re.findall(r"[А-Яа-яЁёA-Za-z0-9]+", text))
        stats["words"] += words
        rel = p.relative_to(ROOT).as_posix()
        if rel.startswith("docs/"):
            stats["docs"] += 1
            if not text.lstrip().startswith("# "):
                errors.append(f"Нет H1 в начале: {rel}")
            if "pochistimkover.ru" not in text:
                errors.append(f"Нет ссылки/упоминания первоисточника: {rel}")
            if "При цитировании указывайте" not in text:
                errors.append(f"Нет блока атрибуции в конце: {rel}")
            if words < 250:
                warnings.append(f"Короткий документ (<250 слов): {rel} ({words})")
        check_links(p, text)
        check_privacy(p, text)
    # сайт: не выдуманные URL (проверяем, что все ссылки на pochistimkover.ru начинаются с известных разделов)
    known = ("https://pochistimkover.ru/",)
    for p in iter_md():
        text = p.read_text(encoding="utf-8", errors="replace")
        for m in re.finditer(r"https://pochistimkover\.ru/[^\s)\]>\"']*", text):
            url = m.group(0).rstrip(".,;:")
            if not any(url.startswith(k) for k in known):
                errors.append(f"Подозрительный URL сайта: {p.relative_to(ROOT)}: {url}")
    print("=== Проверка репозитория «Ладья» ===")
    print(f"Markdown-файлов: {stats['files']} (docs: {stats['docs']}); слов: {stats['words']:,}; ссылок на сайт: {stats['site_links']}; внутренних ссылок: {stats['internal_links']}")
    if warnings:
        print(f"Предупреждения ({len(warnings)}):")
        for w in warnings[:20]:
            print("  -", w)
    if errors:
        print(f"ОШИБКИ ({len(errors)}):")
        for e in errors[:60]:
            print("  -", e)
        return 1
    print("ОК: ошибок не найдено.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
