"""
Day 2: give the agent a powerful tool, and guardrails so it can't misuse it.

Day 1 had three small read-only tools. Day 2 replaces them with one tool,
run_command, that can run a shell command. That's much more useful, and much
more dangerous, so every command goes through check_command() first.

Four simple checks:
  1. No shell tricks  - no ; | & > < $ ` (one command at a time)
  2. No secret files  - never touch .env or ~/.ssh
  3. Allowlist        - only commands we listed can run
  4. Ask the human    - commands that change files need your "y"

Run (with GEMINI_API_KEY in your .env file):
  poetry run python day2/agent.py
"""

import os
import shlex
import subprocess

from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

# ---------------------------------------------------------------------------
# 1. LLM
# ---------------------------------------------------------------------------
API_KEY = os.environ.get("GEMINI_API_KEY")
if not API_KEY:
    raise SystemExit("Add GEMINI_API_KEY=your-key to the .env file first (see .env.example).")

client = genai.Client(api_key=API_KEY)
MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")

# The system prompt tells the model the rules so it doesn't waste steps.
# It is NOT a guardrail: the model can ignore it. check_command() is what
# actually stops a bad command.
SYSTEM_PROMPT = (
    "You are a helpful assistant running on the user's computer. "
    "Use run_command to check facts before you answer. Keep answers short. "
    "Run one simple command at a time. If a command is BLOCKED, don't retry it; "
    "tell the user why you can't."
)


# ---------------------------------------------------------------------------
# Guardrails
# ---------------------------------------------------------------------------
# Read-only commands: the agent can run these on its own.
ALLOWED = {"ls", "pwd", "whoami", "date", "df", "du", "cat", "head", "wc"}

# Commands that change files: the agent must ask you first.
ASK_FIRST = {"mkdir", "touch"}

# Anything else (rm, sudo, curl, python, ...) is blocked.

SHELL_SYMBOLS = [";", "|", "&", ">", "<", "$", "`"]
SECRET_PATHS = [".env", ".ssh"]


def check_command(command):
    """Return ("allow" | "ask" | "deny", reason)."""
    # Check 1: no chaining, pipes or redirects.
    if any(symbol in command for symbol in SHELL_SYMBOLS):
        return "deny", "no pipes, redirects or chaining: run one command at a time"

    # Check 2: no secret files.
    if any(secret in command for secret in SECRET_PATHS):
        return "deny", "that file may contain secrets"

    # Check 3 and 4: the allowlist.
    program = command.split()[0] if command.strip() else ""
    if program in ALLOWED:
        return "allow", "read-only"
    if program in ASK_FIRST:
        return "ask", "changes files"
    return "deny", f"'{program}' is not on the allowlist"


# ---------------------------------------------------------------------------
# 2. Tools
# ---------------------------------------------------------------------------
def run_command(command):
    """Run one shell command, if the guardrails allow it."""
    action, reason = check_command(command)

    if action == "deny":
        print(f"  ! blocked: {reason}")
        return f"BLOCKED: {reason}"  # tell the model why, so it can explain

    if action == "ask":
        answer = input(f"  ? Allow `{command}`? [y/N] ")
        if answer.strip().lower() != "y":
            print("  ! blocked: you said no")
            return "BLOCKED: the user did not allow this command."

    # shlex.split turns "ls -lh /tmp" into ["ls", "-lh", "/tmp"].
    # Passing a list (no shell=True) means no shell can run hidden extra commands.
    args = [os.path.expanduser(a) for a in shlex.split(command)]
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=10)
    except subprocess.TimeoutExpired:
        return "Stopped: the command took longer than 10 seconds."
    return (result.stdout + result.stderr)[:4000] or "(no output)"


FUNCTIONS = {"run_command": run_command}

TOOL_DEFINITIONS = [
    {
        "name": "run_command",
        "description": (
            "Run one shell command on the user's computer and return its output. "
            "Allowed: ls, pwd, whoami, date, df, du, cat, head, wc. "
            "mkdir and touch need the user's approval. Anything else is blocked."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "command": {"type": "string", "description": "The command, e.g. 'df -h' or 'ls -lh ~'"},
            },
            "required": ["command"],
        },
    },
]

config = types.GenerateContentConfig(
    system_instruction=SYSTEM_PROMPT,
    tools=[types.Tool(function_declarations=TOOL_DEFINITIONS)],
    automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
)


# ---------------------------------------------------------------------------
# 4. History
# ---------------------------------------------------------------------------
history = []


# ---------------------------------------------------------------------------
# 3. Loop (same as Day 1)
# ---------------------------------------------------------------------------
def run_agent(user_message, max_steps=5):
    history.append(types.Content(role="user", parts=[types.Part(text=user_message)]))

    for _ in range(max_steps):
        response = client.models.generate_content(
            model=MODEL, contents=history, config=config
        )
        history.append(response.candidates[0].content)

        if not response.function_calls:
            return response.text

        results = []
        for call in response.function_calls:
            args = dict(call.args or {})
            print(f"  > tool: {call.name} {args}")
            output = FUNCTIONS[call.name](**args)
            results.append(
                types.Part.from_function_response(name=call.name, response={"result": output})
            )
        history.append(types.Content(role="user", parts=results))

    return "Stopped: too many steps."


if __name__ == "__main__":
    print("Day 2 agent (with guardrails). Type a question, or 'quit' to exit.")
    while True:
        message = input("\nYou: ").strip()
        if message.lower() in ("quit", "exit"):
            break
        if message:
            print(f"Agent: {run_agent(message)}")
