#!/usr/bin/env python3
"""Claude Code status line: model, context used/left, cost of this session and of today.

Claude Code runs this script, sends session data as JSON on stdin, and shows
whatever it prints at the bottom of the screen. Python standard library only,
no network.

Usage in ~/.claude/settings.json:

    "statusLine": {"type": "command", "command": "~/.claude/cost_statusline.py"}

Options:
    --state-dir DIR   where to keep the small daily cost files
                      (default: ~/.claude/cost-statusline)
    --no-color        print without ANSI colors
"""
import argparse
import json
import os
import sys
import time

DEFAULT_STATE_DIR = os.path.join("~", ".claude", "cost-statusline")
DAYS_KEPT = 14

DIM = "\033[2m"
RESET = "\033[0m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
RED = "\033[31m"
CYAN = "\033[36m"


# ---- reading what Claude Code sends -------------------------------------------

def _num(value):
    """A number from the JSON, or None if missing, null or not a number."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    return None


def guess_window(model_id):
    """Fallback context size, only used if Claude Code doesn't send one."""
    return 1_000_000 if "1m" in (model_id or "").lower() else 200_000


def tokens_from_transcript(path):
    """Fallback for older Claude Code versions without `context_window`:
    input + cache tokens of the latest message in the transcript file."""
    used = 0
    try:
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                try:
                    usage = (json.loads(line).get("message") or {}).get("usage")
                except Exception:
                    continue
                if not isinstance(usage, dict):
                    continue
                total = sum(
                    (usage.get(k) or 0)
                    for k in ("input_tokens", "cache_read_input_tokens",
                              "cache_creation_input_tokens")
                )
                if total:
                    used = total
    except Exception:
        pass
    return used


def context_info(data):
    """(tokens used, window size, percent left)."""
    model_id = (data.get("model") or {}).get("id") or ""
    ctx = data.get("context_window") or {}
    window = _num(ctx.get("context_window_size")) or guess_window(model_id)
    used = _num(ctx.get("total_input_tokens"))
    if used is None:
        used = float(tokens_from_transcript(data.get("transcript_path") or ""))
    # Claude Code's own number counts toward auto-compact, so prefer it.
    left = _num(ctx.get("remaining_percentage"))
    if left is None:
        left = max(0.0, 100.0 - used / window * 100.0)
    return used, window, left


# ---- today's total ------------------------------------------------------------
#
# Claude Code only knows the cost of the current session. To add up a whole day
# we keep one small file per session per day:
#     <state-dir>/YYYY-MM-DD/<session_id>.json
#         {"start": cost before today, "last": latest cost, "banked": ...}
# Today's cost = sum of (last - start + banked). Each session writes only its
# own file, so two sessions open at once never overwrite each other.

def day_of(ts):
    return time.strftime("%Y-%m-%d", time.localtime(ts))


def _safe(text):
    return "".join(ch for ch in str(text or "") if ch.isalnum() or ch in "-_")[:80]


def _read(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            value = json.load(f)
        return value if isinstance(value, dict) else None
    except Exception:
        return None


def _write(path, value):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(value, f)
    os.replace(tmp, path)


def _day_dirs(state_dir):
    try:
        return sorted(d for d in os.listdir(state_dir)
                      if len(d) == 10 and d[4] == "-" and d[7] == "-")
    except Exception:
        return []


def _cost_before_today(state_dir, session, today):
    """Latest cost this session reached on an earlier day (a resumed session)."""
    for day in reversed([d for d in _day_dirs(state_dir) if d < today]):
        entry = _read(os.path.join(state_dir, day, session + ".json"))
        if entry and _num(entry.get("last")) is not None:
            return float(entry["last"])
    return 0.0


def _prune(state_dir, now):
    cutoff = day_of(now - DAYS_KEPT * 86400)
    for day in _day_dirs(state_dir):
        if day >= cutoff:
            continue
        base = os.path.join(state_dir, day)
        try:
            for name in os.listdir(base):
                os.remove(os.path.join(base, name))
            os.rmdir(base)
        except Exception:
            pass


def record_cost(state_dir, session_id, cost, now=None):
    """Save this session's cost in today's file. Returns nothing; never raises."""
    session = _safe(session_id)
    if not session or cost is None:
        return
    now = time.time() if now is None else now
    today = day_of(now)
    try:
        base = os.path.join(state_dir, today)
        path = os.path.join(base, session + ".json")
        entry = _read(path)
        if entry is None:
            os.makedirs(base, exist_ok=True)
            start = _cost_before_today(state_dir, session, today)
            entry = {"start": start, "last": start, "banked": 0.0}
            _prune(state_dir, now)
        last = float(entry.get("last") or 0)
        start = float(entry.get("start") or 0)
        if cost < last:
            # The counter went back to zero: keep what was already spent today.
            entry["banked"] = float(entry.get("banked") or 0) + max(0.0, last - start)
            entry["start"] = 0.0
        entry["last"] = cost
        entry["updated_at"] = now
        _write(path, entry)
    except Exception:
        pass


def today_total(state_dir, now=None):
    now = time.time() if now is None else now
    base = os.path.join(state_dir, day_of(now))
    total = 0.0
    try:
        names = os.listdir(base)
    except Exception:
        return 0.0
    for name in names:
        if not name.endswith(".json"):
            continue
        entry = _read(os.path.join(base, name)) or {}
        last = float(entry.get("last") or 0)
        start = float(entry.get("start") or 0)
        total += max(0.0, last - start) + float(entry.get("banked") or 0)
    return total


# ---- output -------------------------------------------------------------------

def money(value):
    return "$%.2f" % value


def tokens(value):
    if value >= 1_000_000:
        return "%gM" % round(value / 1_000_000, 1)
    return "%dk" % round(value / 1000)


def build_line(data, state_dir, color=True, now=None):
    def paint(code, text):
        return code + text + RESET if color else text

    model = (data.get("model") or {}).get("display_name") or "Claude"
    used, window, left = context_info(data)
    ctx_color = RED if left <= 10 else YELLOW if left <= 30 else GREEN
    parts = [
        paint(CYAN, model),
        paint(ctx_color, "%s/%s · %d%% left" % (tokens(used), tokens(window), round(left))),
    ]

    cost = _num((data.get("cost") or {}).get("total_cost_usd"))
    if cost is not None:
        record_cost(state_dir, data.get("session_id"), cost, now=now)
        parts.append(paint(DIM, "session ") + money(cost))
        parts.append(paint(DIM, "today ") + money(today_total(state_dir, now=now)))
    return "  ".join(parts)


def main(argv=None, stdin=None):
    parser = argparse.ArgumentParser(description="Claude Code cost status line")
    parser.add_argument("--state-dir", default=DEFAULT_STATE_DIR)
    parser.add_argument("--no-color", action="store_true")
    args = parser.parse_args(argv)
    try:
        data = json.load(stdin or sys.stdin)
        if not isinstance(data, dict):
            data = {}
    except Exception:
        data = {}
    state_dir = os.path.expanduser(args.state_dir)
    sys.stdout.write(build_line(data, state_dir, color=not args.no_color))


if __name__ == "__main__":
    main()
