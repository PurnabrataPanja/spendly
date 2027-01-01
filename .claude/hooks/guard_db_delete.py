"""
PreToolUse hook for Spendly: warn before a tool call deletes or overwrites
expense_tracker.db.

The database is gitignored, so a deleted database has no copy in git and cannot
be restored. This hook is advisory: it prints a warning and always exits 0, so
the command still runs and still goes through the normal permission prompt.

Scope is deliberate. It covers destruction of the FILE only. SQL-level
destruction (DROP TABLE, DELETE FROM) is not covered, because
.claude/specs/04-profile-page.md and .claude/specs/05-profile-page-backend-routes.md
instruct the tester to run targeted "DELETE FROM users WHERE email = ..."
statements by hand to exercise the profile flow. Flagging those would fight a
documented workflow.
"""

import json
import re
import sys

# ------------------------------------------------------------------ #
# What counts as the target and as a destructive act                  #
# ------------------------------------------------------------------ #

# The database can be named directly, or reached through db.py's DB_PATH
# constant inside an inline script. The lookahead stops the name from matching
# inside a longer filename, so "expense_tracker.db.bak" is treated as the
# backup copy rather than as the database itself.
FILE_NAME = r"expense[_-]?tracker\.db"
TARGET = r"(" + FILE_NAME + r"(?![\w.\-])|DB_PATH)"

# Stands in for "these two words are near each other". Bounded, so a long
# command cannot make the match backtrack pathologically, and it stops at
# statement separators so that "rm report.tmp; ls expense_tracker.db" is not
# read as one destructive statement.
GAP = r"[^;|&\n]{0,200}?"

# Rules that scan a shell command (the Bash and PowerShell tools).
COMMAND_RULES = (
    (
        "delete/remove the file",
        re.compile(
            r"\b(rm|del|erase|unlink|remove-item|ri|rmdir)\b" + GAP + TARGET,
            re.IGNORECASE,
        ),
    ),
    (
        "move or rename the file out of the way",
        re.compile(
            r"\b(mv|move|move-item|ren|rename|rename-item)\b" + GAP + TARGET,
            re.IGNORECASE,
        ),
    ),
    (
        "overwrite or truncate the file",
        re.compile(
            r"\b(clear-content|set-content|out-file|new-item|add-content|truncate|shred)\b"
            + GAP
            + TARGET,
            re.IGNORECASE,
        ),
    ),
    (
        "redirect output onto the file",
        # The gap stops at whitespace here: this matches the redirect TARGET
        # itself, not any mention of the filename later in the command.
        re.compile(r"(>|>>|:>)\s*[^\s;|&\n]{0,150}?" + TARGET, re.IGNORECASE),
    ),
    (
        "remove the file from an inline script",
        re.compile(
            r"(os\.(remove|unlink)|shutil\.rmtree|\.unlink\()" + GAP + TARGET,
            re.IGNORECASE,
        ),
    ),
    (
        "recursive force delete of a whole directory",
        re.compile(
            r"\b(rm|del|erase|remove-item|ri)\b"
            r"[\s\S]{0,80}?"
            r"(-[a-z]*r[a-z]*f|-[a-z]*f[a-z]*r|-recurse[\s\S]{0,30}-force)"
            r"[\s\S]{0,120}?"
            # Also catches a recursive force delete of the project directory
            # itself, which takes the gitignored database with it. The bare "/"
            # has to stand alone as an argument, so that a path which merely
            # ends in a slash is not read as the filesystem root.
            r"(\*|\.|\./|\.\\|(?<![\w.\\/-])/(?![\w.\\-])|expense[_-]tracker"
            r"|\$CLAUDE_PROJECT_DIR|\$\{CLAUDE_PROJECT_DIR\})"
            # The target has to end there: a longer path such as ./subdir is a
            # narrower delete and is left alone. A trailing slash may follow,
            # but it must not be followed by more path.
            r"(?:[\\/](?![\w.\\\-])|(?![\w.\\/\-]))",
            re.IGNORECASE,
        ),
    ),
    (
        "find would delete matching files",
        re.compile(
            r"\bfind\b[^\n]*(\.db\b|\*\.db)" + GAP + r"(-delete\b|-exec\s+rm\b)",
            re.IGNORECASE,
        ),
    ),
    (
        "git clean would remove ignored files",
        # Case-sensitive on purpose: -x and -X remove ignored files, and the
        # database is one of them. Plain "git clean -fd" leaves it alone.
        re.compile(r"\bgit\s+clean\b[^\n]*?\s-[a-zA-Z]*[xX]"),
    ),
)

# Commands that mention the database but keep it recoverable, so warning about
# them would be noise. Renaming it to a name that still contains the original
# leaves a usable copy behind, which is the advice the warning itself gives.
SAFE_RULES = (
    re.compile(r"\bmv\b" + GAP + FILE_NAME + r"\S*\s+\S*" + FILE_NAME, re.IGNORECASE),
)

# Rules that scan a file path (the Write tool, which would overwrite the file).
PATH_RULES = (
    (
        "overwrite the file through the Write tool",
        re.compile(r"(^|[\\/])expense[_-]?tracker\.db$", re.IGNORECASE),
    ),
)

# ------------------------------------------------------------------ #
# Entry point                                                         #
# ------------------------------------------------------------------ #


def read_payload():
    """Parse the hook payload from stdin, tolerating empty or malformed input."""
    try:
        raw = sys.stdin.buffer.read().decode("utf-8", "replace")
    except Exception:
        return {}
    if not raw.strip():
        return {}
    try:
        payload = json.loads(raw)
    except ValueError:
        return {}
    return payload if isinstance(payload, dict) else {}


def subject_of(payload):
    """Return the tool name and the text worth scanning for it."""
    tool_name = str(payload.get("tool_name", ""))
    tool_input = payload.get("tool_input")
    if not isinstance(tool_input, dict):
        return tool_name, ""
    if tool_name in ("Bash", "PowerShell"):
        return tool_name, str(tool_input.get("command", ""))
    if tool_name == "Write":
        return tool_name, str(tool_input.get("file_path", ""))
    return tool_name, ""


def first_match(tool_name, subject):
    """Return the label of the first rule that matches, or None."""
    if tool_name in ("Bash", "PowerShell"):
        rules = COMMAND_RULES
        for pattern in SAFE_RULES:
            if pattern.search(subject):
                return None
    elif tool_name == "Write":
        rules = PATH_RULES
    else:
        rules = ()

    for label, pattern in rules:
        if pattern.search(subject):
            return label
    return None


def emit_warning(label, subject):
    excerpt = " ".join(subject.split())
    if len(excerpt) > 200:
        excerpt = excerpt[:197] + "..."

    user_message = (
        "DB GUARD: this command matches \"{label}\" and would affect "
        "expense_tracker.db, which is gitignored, so git holds no copy to restore "
        "it from. The command was NOT blocked - press Esc to stop it if this was "
        "not intended."
    ).format(label=label)

    model_context = (
        "DB GUARD WARNING: the tool call about to run matches the rule \"{label}\" "
        "and appears to delete or overwrite expense_tracker.db, which is gitignored "
        "and therefore unrecoverable. Subject: {excerpt}\n"
        "Confirm with the user that destroying the database is intended before "
        "proceeding. If it is, copy it aside first (for example to "
        "expense_tracker.db.bak) so the data is still recoverable."
    ).format(label=label, excerpt=excerpt)

    print(
        json.dumps(
            {
                "systemMessage": user_message,
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "additionalContext": model_context,
                },
            }
        )
    )


def main():
    payload = read_payload()
    tool_name, subject = subject_of(payload)
    if not subject:
        return

    label = first_match(tool_name, subject)
    if label is None:
        return

    emit_warning(label, subject)


if __name__ == "__main__":
    # Never break or block the session: a hook crash must not look like a denial.
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
