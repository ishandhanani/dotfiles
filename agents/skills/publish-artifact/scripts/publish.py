#!/usr/bin/env python3
"""Check, publish, and index artifacts. The only supported way to write into the artifact directory.

    publish.py check   <type> <slug> <draft-dir>   validate a draft; changes nothing
    publish.py publish <type> <slug> <draft-dir>   validate, copy into place, rebuild the index, check the link
    publish.py index                                rebuild the index page only

A draft directory holds index.md (with frontmatter), an optional details.md, and an optional assets/
directory, nothing else. It is published to <ARTIFACT_DIR>/<type>/<created>-<slug>/ and served at
<ARTIFACT_URL>/<type>/<created>-<slug>/. The target is read from ~/.config/publish-artifact/config;
without that file this machine cannot publish.
"""

import argparse
import datetime
import html
import os
import re
import shutil
import sys
import urllib.request
from pathlib import Path

import yaml

CONFIG = Path(os.environ.get("PUBLISH_ARTIFACT_CONFIG", Path.home() / ".config/publish-artifact/config"))

# Type -> (description shown on the index, main-page prose budget in words).
TYPES = {
    "bench": ("Measured results: runs, A/B comparisons, performance.", 250),
    "pr": ("Pull request walkthroughs and reviews too long for GitHub.", 400),
    "design": ("Proposals, DEP and RFC drafts, explainers.", 600),
}
STATUSES = ("current", "superseded")
REQUIRED = ("type", "title", "summary", "created", "updated", "status", "sources")
OPTIONAL = ("superseded_by",)
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+){0,5}")
BANNED_SLUG_WORDS = {"final", "latest", "new", "draft", "tmp", "temp", "copy", "old", "fixed", "updated"}
ASSET_EXTENSIONS = {".svg", ".png", ".jpg", ".jpeg", ".json", ".csv", ".html", ".txt"}
MAX_FILE_BYTES = 5 << 20
MAX_TOTAL_BYTES = 25 << 20
SECRETS = [
    (re.compile(r"gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}"), "GitHub token"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "AWS access key"),
    (re.compile(r"\bxox[abpr]-[A-Za-z0-9-]{10,}"), "Slack token"),
    (re.compile(r"\bhf_[A-Za-z0-9]{30,}"), "Hugging Face token"),
    (re.compile(r"\bnvapi-[A-Za-z0-9_-]{20,}"), "NVIDIA API key"),
    (re.compile(r"\bsk-[A-Za-z0-9_-]{20,}"), "API secret key"),
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "private key"),
    (re.compile(r"\$2[aby]\$\d\d\$[./A-Za-z0-9]{53}"), "password hash"),
    (re.compile(r"(?i)\b(password|passwd|secret|api[_-]?key|token)\s*[:=]\s*['\"]?[A-Za-z0-9/+_.-]{12,}"), "credential assignment"),
]
LINK = re.compile(r"!?\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")


class Failed(Exception):
    pass


def load_config():
    if not CONFIG.exists():
        sys.exit(f"{CONFIG} is missing: this machine cannot publish artifacts.")
    values = {}
    for line in CONFIG.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip()
    return Path(values["ARTIFACT_DIR"]), values["ARTIFACT_URL"].rstrip("/")


def split_frontmatter(text):
    if not text.startswith("---\n"):
        raise Failed("index.md must start with a '---' frontmatter block")
    end = text.find("\n---\n", 4)
    if end < 0:
        raise Failed("index.md frontmatter is not closed with '---'")
    try:
        meta = yaml.safe_load(text[4:end])
    except yaml.YAMLError as error:
        raise Failed(f"index.md frontmatter is not valid YAML (quote values that contain ': '): {error}")
    if not isinstance(meta, dict):
        raise Failed("index.md frontmatter must be a mapping")
    return meta, text[end + 5 :]


def as_date(value, key):
    if isinstance(value, datetime.date):
        return value.isoformat()
    if isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return value
    raise Failed(f"frontmatter {key} must be a YYYY-MM-DD date, got {value!r}")


def check_meta(meta, kind, root):
    errors = []
    missing = [key for key in REQUIRED if key not in meta]
    if missing:
        errors.append(f"frontmatter is missing: {', '.join(missing)}")
    unknown = sorted(set(meta) - set(REQUIRED) - set(OPTIONAL))
    if unknown:
        errors.append(f"frontmatter has unknown keys: {', '.join(unknown)}")
    if errors:
        raise Failed("; ".join(errors))
    if meta["type"] != kind:
        errors.append(f"frontmatter type is {meta['type']!r} but you are publishing as {kind!r}")
    for key, limit in (("title", 120), ("summary", 200)):
        value = meta[key]
        if not isinstance(value, str) or not value.strip() or "\n" in value.strip() or len(value) > limit:
            errors.append(f"frontmatter {key} must be one line of at most {limit} characters")
    meta["created"] = as_date(meta["created"], "created")
    meta["updated"] = as_date(meta["updated"], "updated")
    if meta["updated"] < meta["created"]:
        errors.append("frontmatter updated is earlier than created")
    if meta["status"] not in STATUSES:
        errors.append(f"frontmatter status must be one of {STATUSES}")
    sources = meta["sources"]
    if not isinstance(sources, list) or not sources or not all(isinstance(s, str) and s.strip() for s in sources):
        errors.append("frontmatter sources must be a non-empty list of strings (repo@commit, PR URL, data paths)")
    if meta["status"] == "superseded":
        target = meta.get("superseded_by")
        if not isinstance(target, str) or not (root / target / "index.md").exists():
            errors.append("a superseded artifact needs superseded_by: <type>/<created>-<slug> of a published artifact")
    elif "superseded_by" in meta:
        errors.append("superseded_by is only allowed with status: superseded")
    if errors:
        raise Failed("; ".join(errors))


def prose_words(body):
    body = re.sub(r"```.*?```", "", body, flags=re.S)
    lines = [line for line in body.splitlines() if not line.lstrip().startswith(("|", "!["))]
    return len(re.findall(r"[A-Za-z0-9][A-Za-z0-9'.,%/×x-]*", "\n".join(lines)))


def check_links(md_path, text, draft, root, errors, referenced):
    for target in LINK.findall(text):
        if re.match(r"(?i)(https?|mailto):", target) or target.startswith("#"):
            continue
        if re.match(r"(?i)file:", target):
            errors.append(f"{md_path.name}: file:// links do not work for readers: {target}")
            continue
        path = target.split("#", 1)[0].split("?", 1)[0]
        if path.startswith("/a/"):
            if not (root / path[3:]).exists():
                errors.append(f"{md_path.name}: link to a missing artifact: {target}")
            continue
        if path.startswith("/"):
            errors.append(f"{md_path.name}: absolute links must point into /a/ or use https://: {target}")
            continue
        resolved = (md_path.parent / path).resolve() if path not in ("", ".", "./") else draft / "index.md"
        if resolved.is_dir():
            resolved = resolved / "index.md"
        if not resolved.is_relative_to(draft.resolve()) or not resolved.exists():
            errors.append(f"{md_path.name}: broken link: {target}")
        else:
            referenced.add(resolved)


def check_draft(kind, slug, draft, root):
    """Validate a draft; return (meta, folder name, warnings). Raise Failed with every error found."""
    errors, warnings = [], []
    if kind not in TYPES:
        raise Failed(f"unknown type {kind!r}; types are {', '.join(TYPES)}. Ask the user before adding one.")
    if not SLUG.fullmatch(slug):
        errors.append("slug must be lowercase words joined by '-', at most 6 words, no date (the date comes from created)")
    if re.match(r"\d{4}-\d{2}", slug):
        errors.append("slug must not start with a date; it comes from frontmatter created")
    banned = sorted(BANNED_SLUG_WORDS & set(slug.split("-")) | {w for w in slug.split("-") if re.fullmatch(r"v\d+", w)})
    if banned:
        errors.append(f"slug must name the subject, not its state: remove {', '.join(banned)}")
    if not draft.is_dir():
        raise Failed(f"draft directory {draft} does not exist")
    index = draft / "index.md"
    if not index.is_file():
        raise Failed("draft has no index.md")

    total = 0
    for path in sorted(draft.rglob("*")):
        rel = path.relative_to(draft)
        if path.is_symlink():
            errors.append(f"symlinks are not allowed: {rel}")
            continue
        if any(part.startswith(".") for part in rel.parts):
            errors.append(f"hidden files are not allowed: {rel}")
            continue
        if path.is_dir():
            if rel.parts[0] != "assets" or len(rel.parts) > 2:
                errors.append(f"only an assets/ directory (one level of subfolders) is allowed: {rel}")
            continue
        top_level = len(rel.parts) == 1
        if top_level and path.name not in ("index.md", "details.md"):
            errors.append(f"only index.md and details.md go at the top level; move {rel} into assets/")
        if not top_level and (rel.parts[0] != "assets" or path.suffix.lower() not in ASSET_EXTENSIONS):
            errors.append(f"assets/ holds only {', '.join(sorted(ASSET_EXTENSIONS))} files: {rel}")
        size = path.stat().st_size
        total += size
        if size > MAX_FILE_BYTES:
            errors.append(f"{rel} is {size >> 20} MiB; the limit is {MAX_FILE_BYTES >> 20} MiB per file")
        if path.suffix.lower() in (".md", ".svg", ".json", ".csv", ".html", ".txt"):
            text = path.read_text(errors="replace")
            for pattern, name in SECRETS:
                if pattern.search(text):
                    errors.append(f"{rel} contains something that looks like a {name}; remove it")
    if total > MAX_TOTAL_BYTES:
        errors.append(f"draft is {total >> 20} MiB; the limit is {MAX_TOTAL_BYTES >> 20} MiB")

    text = index.read_text()
    try:
        meta, body = split_frontmatter(text)
    except Failed as error:
        errors.append(str(error))
        raise Failed("\n".join(f"- {e}" for e in errors))
    try:
        check_meta(meta, kind, root)
    except Failed as error:
        errors.append(str(error))
    if re.search(r"(?m)^# ", body):
        errors.append("index.md must not have a '# ' heading: the page title comes from frontmatter title")
    referenced = set()
    check_links(index, body, draft, root, errors, referenced)
    details = draft / "details.md"
    if details.exists():
        if details.resolve() not in referenced:
            errors.append("index.md must link to details.md (one link at the bottom)")
        details_text = details.read_text()
        if details_text.startswith("---\n"):
            errors.append("details.md must not have frontmatter; only index.md does")
        check_links(details, details_text, draft, root, errors, referenced)

    words = prose_words(body)
    budget = TYPES[kind][1]
    if words > budget:
        warnings.append(f"index.md has about {words} words of prose; the {kind} budget is {budget}. Move detail to details.md.")
    for asset in sorted((draft / "assets").rglob("*")) if (draft / "assets").is_dir() else []:
        if asset.is_file() and asset.suffix.lower() in (".svg", ".png", ".jpg", ".jpeg", ".html") and asset.resolve() not in referenced:
            warnings.append(f"{asset.relative_to(draft)} is not linked from any page")

    folder = f"{meta.get('created', '')}-{slug}" if isinstance(meta.get("created"), str) else slug
    type_dir = root / kind
    if type_dir.is_dir() and not errors:
        same_slug = [d.name for d in type_dir.iterdir() if re.fullmatch(r"\d{4}-\d{2}-\d{2}-" + re.escape(slug), d.name)]
        others = [name for name in same_slug if name != folder]
        if others:
            errors.append(
                f"{kind}/{others[0]} already uses this slug. To update it keep created: {others[0][:10]}; "
                "for a different artifact pick a different slug."
            )
    if errors:
        raise Failed("\n".join(f"- {e}" for e in errors))
    return meta, folder, warnings


def load_entries(root):
    entries = {kind: [] for kind in TYPES}
    for kind in TYPES:
        for index in sorted((root / kind).glob("*/index.md")) if (root / kind).is_dir() else []:
            if index.parent.name.startswith("."):
                continue
            try:
                meta, _ = split_frontmatter(index.read_text())
            except Failed:
                continue
            meta["folder"] = f"{kind}/{index.parent.name}"
            for key in ("created", "updated"):
                if isinstance(meta.get(key), datetime.date):
                    meta[key] = meta[key].isoformat()
            entries[kind].append(meta)
        entries[kind].sort(key=lambda m: (str(m.get("created", "")), m["folder"]), reverse=True)
    return entries


def render_index(entries, kinds, heading):
    esc = lambda value: html.escape(str(value))
    sections = []
    for kind in kinds:
        description = TYPES[kind][0]
        rows = []
        for meta in entries[kind]:
            superseded = meta.get("status") == "superseded"
            note = ""
            if superseded and meta.get("superseded_by"):
                note = f' <span class="tag">superseded by <a href="/a/{esc(meta["superseded_by"])}/">{esc(meta["superseded_by"])}</a></span>'
            updated = f' · updated {esc(meta["updated"])}' if meta.get("updated") != meta.get("created") else ""
            rows.append(
                f'<li class="{"old" if superseded else ""}"><span class="date">{esc(meta.get("created", ""))}</span>'
                f'<div><a href="/a/{esc(meta["folder"])}/">{esc(meta.get("title", meta["folder"]))}</a>{note}'
                f'<p>{esc(meta.get("summary", ""))}<span class="muted">{updated}</span></p></div></li>'
            )
        body = "\n".join(rows) if rows else '<li class="empty">Nothing published yet.</li>'
        sections.append(f'<h2 id="{kind}">{kind}</h2><p class="muted">{esc(description)}</p><ul>{body}</ul>')
    crumb = '' if len(kinds) > 1 else '<p class="muted"><a href="/a/">Artifacts</a></p>\n'
    page = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(heading)}</title>
<style>
  body {{ margin: 0; background: #fcfcfb; color: #0b0b0b; font: 15px/1.55 -apple-system, "Segoe UI", Helvetica, Arial, sans-serif; }}
  main {{ max-width: 1000px; margin: 0 auto; padding: 32px 24px 64px; }}
  h1 {{ font-size: 26px; margin: 0 0 4px; }} h2 {{ font-size: 18px; margin: 32px 0 0; }}
  a {{ color: #1c5cab; }} .muted, .date {{ color: #52514e; font-size: 13px; }}
  ul {{ list-style: none; padding: 0; margin: 8px 0 0; }}
  li {{ display: flex; gap: 16px; padding: 10px 0; border-top: 1px solid #e4e3df; }}
  li p {{ margin: 2px 0 0; }} .date {{ flex: 0 0 90px; padding-top: 2px; }}
  li.old a, li.old p {{ color: #8a8984; }} .tag {{ font-size: 12px; color: #8a8984; }}
  li.empty {{ color: #8a8984; }}
</style>
</head>
<body>
<main>
{crumb}<h1>{esc(heading)}</h1>
<p class="muted">Generated by the publish-artifact skill; do not edit. Newest first.</p>
{''.join(sections)}
</main>
</body>
</html>
"""
    return page


def write_index(root):
    entries = load_entries(root)
    pages = {root / "index.html": render_index(entries, list(TYPES), "Artifacts")}
    for kind in TYPES:
        if (root / kind).is_dir():
            pages[root / kind / "index.html"] = render_index(entries, [kind], f"Artifacts: {kind}")
    for path, page in pages.items():
        tmp = path.parent / ".index.html.tmp"
        tmp.write_text(page)
        tmp.replace(path)


def http_status(url):
    try:
        with urllib.request.urlopen(url, timeout=10) as response:
            return response.status
    except Exception as error:
        return getattr(error, "code", str(error))


def publish(kind, slug, draft, root, base_url):
    meta, folder, warnings = check_draft(kind, slug, draft, root)
    dest = root / kind / folder
    dest.parent.mkdir(parents=True, exist_ok=True)
    staging = dest.parent / f".staging-{folder}"
    previous = dest.parent / f".previous-{folder}"
    for leftover in (staging, previous):
        if leftover.exists():
            shutil.rmtree(leftover)
    shutil.copytree(draft, staging)
    if dest.exists():
        dest.rename(previous)
    staging.rename(dest)
    if previous.exists():
        shutil.rmtree(previous)
    write_index(root)
    url = f"{base_url}/{kind}/{folder}/"
    statuses = {url: http_status(url), f"{base_url}/": http_status(f"{base_url}/")}
    if (dest / "details.md").exists():
        statuses[f"{url}details.md"] = http_status(f"{url}details.md")
    return url, warnings, statuses


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("check", "publish"):
        p = sub.add_parser(name)
        p.add_argument("type", choices=list(TYPES))
        p.add_argument("slug")
        p.add_argument("draft", type=Path)
    sub.add_parser("index")
    args = parser.parse_args()
    root, base_url = load_config()

    if args.command == "index":
        write_index(root)
        print(f"rebuilt {root / 'index.html'}")
        return
    draft = args.draft.resolve()
    try:
        if args.command == "check":
            _, folder, warnings = check_draft(args.type, args.slug, draft, root)
            print(f"ok: would publish to {base_url}/{args.type}/{folder}/")
        else:
            url, warnings, statuses = publish(args.type, args.slug, draft, root, base_url)
            bad = {u: s for u, s in statuses.items() if s != 200}
            for u, s in statuses.items():
                print(f"{s} {u}")
            if bad:
                sys.exit("published, but some pages did not return 200; check the server notes")
            print(f"published: {url}")
    except Failed as error:
        sys.exit(f"not published:\n{error}")
    for warning in warnings:
        print(f"warning: {warning}")


if __name__ == "__main__":
    main()
