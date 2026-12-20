[Español](README.es.md) · **English**

![claude-code-cost-statusline](assets/banner-en.gif)

# Claude Code Cost Status Line

A status line for Claude Code that shows the model, how much context you've used and have left, and what this session and today have cost.

![Claude Code with the status line at the bottom: model, 84k/200k tokens, 58% left, session $1.23, today $6.80 (invented numbers)](assets/example.png)

## The problem it solves

Claude Code tells you the cost of one session at a time, and only if you ask. If you run several chats a day, you don't see the total until the bill shows up, and you don't notice the context filling up until it compacts on its own. This puts both numbers on screen all the time.

## How to install it

You need Python 3 (macOS and most Linux systems already have it).

1. Download the file into your Claude folder:
   ```bash
   curl -o ~/.claude/cost_statusline.py https://raw.githubusercontent.com/valalfuzzi/claude-code-cost-statusline/main/cost_statusline.py
   ```
2. Let it run as a program:
   ```bash
   chmod +x ~/.claude/cost_statusline.py
   ```
3. Open `~/.claude/settings.json` (create it if it doesn't exist) and add the `statusLine` part. If the file already has other settings, put it next to them, separated by a comma. If it already has a `statusLine`, replace it.
   ```json
   {
     "statusLine": {
       "type": "command",
       "command": "~/.claude/cost_statusline.py"
     }
   }
   ```

**You'll know it worked when** the line shows up at the bottom of Claude Code right after you save the file. Costs start counting from there. On Windows (not tested), use `"command": "python ~/.claude/cost_statusline.py"`.

## What the numbers mean

- **84k/200k**: tokens in the context window right now, out of the model's maximum.
- **58% left**: Claude Code's own figure for room left before it compacts the chat. Green, then yellow under 30%, red under 10%.
- **session**: the cost Claude Code reports for this chat. It's an estimate at list price, so on a Pro or Max plan it's what the usage would cost on the API, not what you pay.
- **today**: the sum of every session since midnight (your local time), even ones you already closed.

To add up the day, the script keeps one tiny file per session in `~/.claude/cost-statusline/`, one folder per day, and deletes folders older than 14 days. To keep them somewhere else, add `--state-dir /your/folder` at the end of the command. Add `--no-color` if your terminal shows odd symbols.

## It's safe because

It only reads the data Claude Code sends it, writes those small cost files, and never connects to the internet. One Python file with no extra packages, so you can read all of it.

<details>
<summary>Technical background</summary>

- **Stack:** one Python 3 file, standard library only. Tested on Python 3.9 and 3.14.
- **Input:** the JSON Claude Code sends on stdin ([docs](https://code.claude.com/docs/en/statusline)). It reads `model.display_name`, `context_window.total_input_tokens`, `context_window.context_window_size`, `context_window.remaining_percentage`, `cost.total_cost_usd` and `session_id`. No price table: the cost comes from Claude Code.
- **Older Claude Code versions:** if `context_window` is missing, it reads the token count of the last message from `transcript_path`, and guesses a 200k window (1M if the model id says so).
- **Daily total:** `<state-dir>/YYYY-MM-DD/<session_id>.json` stores `start` (what the session had cost before today), `last` and `banked`. Today = sum of `last - start + banked`. A session resumed from yesterday only counts what it spent today. If a session's cost goes down (the counter restarted), what it had spent is kept in `banked`. Each session writes only its own file, so parallel chats don't overwrite each other.
- **Limitations:** a day only counts sessions that were open while this status line was installed. Cost from subagents or other tools counts only if Claude Code includes it in `total_cost_usd`.
- **Tests:** `python3 -m unittest discover -s tests` (invented sample data, no network).

</details>

## Questions and next steps

- Shared as-is: open an issue and I'll look when I can.
- Unofficial. Not made by or affiliated with Anthropic.
- MIT license.

## More tools like this

I publish free tools like this one in my newsletter, [Val en Nerd Heart](https://valatnerdheart.substack.com) (in Spanish).

## Who made it

Me, [Valeria Alfuzzi](https://www.valeriaalfuzzi.com), a Notion consultant and AI systems architect at [Nerd Heart](https://nerdheart.net). If you want something like this for your business, or have an idea to make it better, email me at [team@nerdheart.net](mailto:team@nerdheart.net) or visit [valeriaalfuzzi.com](https://www.valeriaalfuzzi.com).
