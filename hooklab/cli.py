"""Command line interface: hooklab analyze / batch / bank / contribute."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import List

from . import __version__
from .analyze import analyze
from .bank import Bank, DEFAULT_BANK, SCHEMA, entry_id, fingerprint
from .hooks import labels as hook_labels
from .dialect import labels as dialect_labels


def _progress(message: str) -> None:
    print(f"  · {message}", flush=True)


def _print_result(result) -> None:
    entry = result.entry
    hook = entry["hook"]
    dialect = entry["dialect"]
    print("")
    print(f"  {entry['id']}  {hook['type']} / {dialect['label']}  (language: {entry['language']})")
    print(f"  hook   : {hook['text'][:110]}")
    print(f"  scores : {hook['confidence']} hook confidence, {dialect['confidence']} dialect confidence")
    print(f"  frames : {entry['visual'].get('frame_count')} frames, {entry['visual'].get('cuts_in_hook')} cuts")
    print(f"  report : {result.report_path}")
    print(f"  json   : {result.json_path}")
    print(f"  bank   : {'added' if result.added_to_bank else 'not added'} ({result.bank_reason})")
    print("")


def cmd_analyze(args) -> int:
    bank = Bank(args.bank) if args.bank else Bank()
    result = analyze(
        args.source,
        out_dir=args.out,
        bank=bank,
        model=args.model,
        language=args.lang,
        prefer_subtitles=args.prefer_subtitles,
        save_to_bank=not args.no_bank,
        progress=_progress if args.progress else None,
    )
    _print_result(result)
    if args.json:
        print(json.dumps(result.entry, ensure_ascii=False, indent=1))
    return 0


def cmd_batch(args) -> int:
    sources: List[str] = []
    if args.file:
        for line in Path(args.file).read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                sources.append(line)
    for item in (args.sources or []):
        # A .txt passed as a positional is a list, not a video.
        if item.endswith(".txt") and os.path.exists(item):
            for line in Path(item).read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line and not line.startswith("#"):
                    sources.append(line)
        else:
            sources.append(item)
    if not sources:
        print("nothing to do: pass URLs or --file", file=sys.stderr)
        return 2

    bank = Bank(args.bank) if args.bank else Bank()
    failures = 0
    for index, source in enumerate(sources, 1):
        print(f"[{index}/{len(sources)}] {source}")
        try:
            result = analyze(source, out_dir=args.out, bank=bank, model=args.model,
                             language=args.lang, prefer_subtitles=args.prefer_subtitles,
                             progress=_progress if args.progress else None)
            _print_result(result)
        except Exception as exc:  # keep the batch going
            failures += 1
            print(f"  failed: {exc}", file=sys.stderr)
    print(f"done: {len(sources) - failures} ok, {failures} failed, bank now {len(bank.entries)} hooks")
    return 0 if failures == 0 else 1


def cmd_bank(args) -> int:
    bank = Bank(args.bank) if args.bank else Bank()
    if args.action == "stats":
        print(json.dumps(bank.stats(), ensure_ascii=False, indent=1))
    elif args.action == "list":
        for entry in bank.entries[: args.limit or None]:
            hook = entry.get("hook") or {}
            print(f"{entry.get('id')}  [{entry.get('language')}/{((entry.get('dialect') or {}).get('label'))}] "
                  f"{hook.get('type')}: {str(hook.get('text', ''))[:100]}")
    elif args.action == "export":
        print(bank.export_prompts(limit=args.limit, dialect=args.dialect, language=args.lang_filter))
    return 0


def cmd_contribute(args) -> int:
    """Turn hooks you added locally into something the project can take back."""
    local = Bank(args.bank) if args.bank else Bank()
    upstream_path = args.upstream or str(DEFAULT_BANK)
    upstream = Bank(upstream_path) if os.path.exists(upstream_path) else Bank.__new__(Bank)
    if not hasattr(upstream, "entries"):
        upstream.entries = []

    known = {e.get("fingerprint") for e in upstream.entries}
    new_entries = [e for e in local.entries if e.get("fingerprint") not in known]

    out = Path(args.out or "hooks-patch.json")
    payload = {
        "schema": SCHEMA,
        "kind": "hook-bank-patch",
        "generated_at": __import__("datetime").datetime.now(
            __import__("datetime").timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "tool": f"arabic-hook-lab {__version__}",
        "entries": new_entries,
    }
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {len(new_entries)} new hooks to {out}")
    print("")
    print("Open a pull request with it:")
    print(f"  1. fork the repo, branch off main")
    print(f"  2. add {out.name} under contributions/ and commit")
    print("  3. open a PR titled 'hooks: add N hooks' and paste the counts below")
    print("")
    print(json.dumps({"new_hooks": len(new_entries),
                      "by_language": _count_by(new_entries, "language")}, ensure_ascii=False))

    if args.pr:
        return _open_pr(out, len(new_entries))
    return 0


def _count_by(entries, key) -> dict:
    out = {}
    for entry in entries:
        value = str(entry.get(key, "?"))
        out[value] = out.get(value, 0) + 1
    return out


def _open_pr(patch: Path, count: int) -> int:
    """Best effort: fork, branch, commit the patch and open a PR with gh."""
    if not count:
        print("nothing to contribute")
        return 0
    if not _has("gh"):
        print("gh is not installed; open the PR by hand with the file above", file=sys.stderr)
        return 1
    repo = "ahmedanewer/arabic-hook-lab"
    branch = f"hooks-{patch.stem}"
    steps = [
        ["gh", "repo", "fork", repo, "--clone=false"],
        ["gh", "repo", "sync", repo],
    ]
    for step in steps:
        subprocess.run(step, check=False)
    print(f"fork ready. Add {patch} under contributions/ and run:")
    print(f"  git checkout -b {branch} && git add contributions/{patch.name} && git commit -m 'hooks: add {count}'")
    print(f"  git push -u origin {branch} && gh pr create --repo {repo} --fill")
    return 0


def _has(tool: str) -> bool:
    from shutil import which
    return which(tool) is not None


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="hooklab",
        description="Arabic-first (and English) hook analyzer for short videos.",
    )
    parser.add_argument("--version", action="version", version=f"arabic-hook-lab {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    def common(p):
        p.add_argument("--bank", help=f"hook bank file (default: {DEFAULT_BANK})")
        p.add_argument("--out", default="out", help="output folder for reports and frames")
        p.add_argument("--model", default="small", help="whisper model: tiny, base, small, medium, large-v3")
        p.add_argument("--lang", default="auto", choices=["auto", "ar", "en"], help="spoken language")
        p.add_argument("--prefer-subtitles", action="store_true",
                       help="use the platform's own captions when it has them")
        p.add_argument("--progress", action="store_true", help="print each pipeline stage as it runs")

    p_analyze = sub.add_parser("analyze", help="analyze one video")
    p_analyze.add_argument("source", help="Reel / TikTok / Shorts URL or a local file")
    p_analyze.add_argument("--no-bank", action="store_true", help="do not append to the bank")
    p_analyze.add_argument("--json", action="store_true", help="print the full record")
    common(p_analyze)
    p_analyze.set_defaults(func=cmd_analyze)

    p_batch = sub.add_parser("batch", help="analyze a list of videos")
    p_batch.add_argument("sources", nargs="*", help="URLs")
    p_batch.add_argument("--file", help="text file with one URL per line")
    common(p_batch)
    p_batch.set_defaults(func=cmd_batch)

    p_bank = sub.add_parser("bank", help="inspect or export the hook bank")
    p_bank.add_argument("--bank", help=f"hook bank file (default: {DEFAULT_BANK})")
    p_bank.add_argument("action", choices=["stats", "list", "export"])
    p_bank.add_argument("--limit", type=int, default=0)
    p_bank.add_argument("--dialect", help="filter an export by dialect label")
    p_bank.add_argument("--lang-filter", help="filter an export by language code")
    p_bank.set_defaults(func=cmd_bank)

    p_contrib = sub.add_parser("contribute", help="package your new hooks for the shared bank")
    p_contrib.add_argument("--upstream", help="the bank you started from (default: the one in data/)")
    p_contrib.add_argument("--out", help="patch file to write")
    p_contrib.add_argument("--pr", action="store_true", help="try to open a pull request with gh")
    p_contrib.set_defaults(func=cmd_contribute)

    p_labels = sub.add_parser("labels", help="print every label the classifier can return")
    p_labels.set_defaults(func=lambda a: (print(json.dumps(
        {"hooks": hook_labels(), "dialects": dialect_labels()}, ensure_ascii=False, indent=1)), 0)[1])

    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
