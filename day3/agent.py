"""
Day 3: a sturdier loop, with a step limit and error handling.

Day 2's agent works when everything goes right. Day 3 handles what goes wrong:
  1. A command fails        - send the exit code and error text back to the model
  2. A tool crashes         - catch the exception and send it back, don't crash
  3. An unknown tool name   - tell the model the tool doesn't exist
  4. The API is busy        - wait and retry (429, 503)
  5. Too many steps         - stop with a clear message

The idea behind 1-3: an error is just another tool result. The model reads it
and tries something else, like a person would.

Run (with GEMINI_API_KEY in your .env file):
  poetry run python day3/agent.py
"""

import os
import shlex
import subprocess
import time

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

load_dotenv()

# ---------------------------------------------------------------------------
# 1. LLM
# ---------------------------------------------------------------------------
API_KEY = os.environ.get("GEMINI_API_KEY")
if not API_KEY:
    raise SystemExit("Add GEMINI_API_KEY=your-key to the .env file first (see .env.example).")

client = genai.Client(api_key=API_KEY)
MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")

SYSTEM_PROMPT = (
    "You are a helpful assistant running on the user's computer. "
    "Use run_command to check facts before you answer. Keep answers short. "
    "Run one simple command at a time. If a command is BLOCKED, don't retry it. "
    "If a command FAILED, read the error and try a different approach."
)

API_RETRIES = 3  # tries when the API is busy


# ---------------------------------------------------------------------------
# Guardrails (same as Day 2)
# ---------------------------------------------------------------------------
ALLOWED = {"ls", "pwd", "whoami", "date", "df", "du", "cat", "head", "wc"}
ASK_FIRST = {"mkdir", "touch"}
SHELL_SYMBOLS = [";", "|", "&", ">", "<", "$", "`"]
SECRET_PATHS = [".env", ".ssh"]


def check_command(command):
    """Return ("allow" | "ask" | "deny", reason)."""
    if any(symbol in command for symbol in SHELL_SYMBOLS):
        return "deny", "no pipes, redirects or chaining: run one command at a time"
    if any(secret in command for secret in SECRET_PATHS):
        return "deny", "that file may contain secrets"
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
        return f"BLOCKED: {reason}"

    if action == "ask":
        answer = input(f"  ? Allow `{command}`? [y/N] ")
        if answer.strip().lower() != "y":
            print("  ! blocked: you said no")
            return "BLOCKED: the user did not allow this command."

    # No try/except here: if shlex.split() or subprocess.run() raises
    # (a bad quote, a timeout), call_tool() below catches it.
    args = [os.path.expanduser(a) for a in shlex.split(command)]
    result = subprocess.run(args, capture_output=True, text=True, timeout=10)

    # Error 1: the command ran but failed. Day 2 sent back only the text,
    # so the model couldn't always tell failure from success. Now we say so.
    if result.returncode != 0:
        print(f"  ! failed: exit code {result.returncode}")
        return f"FAILED (exit code {result.returncode}): {result.stderr.strip()[:2000]}"

    return result.stdout[:4000] or "(no output)"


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
# Error handling
# ---------------------------------------------------------------------------
def call_tool(name, args):
    """Run a tool. Any problem becomes a message for the model, never a crash."""
    # Error 3: the model asked for a tool that doesn't exist.
    if name not in FUNCTIONS:
        return f"ERROR: there is no tool called '{name}'. Available: {list(FUNCTIONS)}"
    try:
        return FUNCTIONS[name](**args)
    except Exception as e:
        # Error 2: the tool crashed (timeout, bad quote, wrong arguments, ...).
        print(f"  ! error: {type(e).__name__}: {e}")
        return f"ERROR: {type(e).__name__}: {e}"


def call_model():
    """Call the model, waiting and retrying if the API is busy."""
    for attempt in range(1, API_RETRIES + 1):
        try:
            return client.models.generate_content(model=MODEL, contents=history, config=config)
        except errors.APIError as e:
            # Error 4: 429 = rate limit, 500/503 = server busy. These often pass,
            # so wait a little longer each time (2s, 4s, ...) and try again.
            # Other errors (400 bad request, 403 bad key) won't fix themselves.
            if e.code not in (429, 500, 503) or attempt == API_RETRIES:
                raise
            wait = 2 ** attempt
            print(f"  ! API error {e.code}, retrying in {wait}s ({attempt}/{API_RETRIES})")
            time.sleep(wait)


# ---------------------------------------------------------------------------
# 4. History
# ---------------------------------------------------------------------------
history = []


# ---------------------------------------------------------------------------
# 3. Loop
# ---------------------------------------------------------------------------
def run_agent(user_message, max_steps=5):
    history.append(types.Content(role="user", parts=[types.Part(text=user_message)]))

    for step in range(1, max_steps + 1):
        response = call_model()
        history.append(response.candidates[0].content)

        if not response.function_calls:
            return response.text

        results = []
        for call in response.function_calls:
            args = dict(call.args or {})
            print(f"  > step {step}: {call.name} {args}")
            output = call_tool(call.name, args)
            results.append(
                types.Part.from_function_response(name=call.name, response={"result": output})
            )
        history.append(types.Content(role="user", parts=results))

    # Error 5: the step limit. Without it, a model that keeps failing would
    # keep calling tools (and costing money) forever.
    return f"Stopped: no answer after {max_steps} steps. Try a simpler question."


if __name__ == "__main__":
    print("Day 3 agent (with error handling). Type a question, or 'quit' to exit.")
    while True:
        message = input("\nYou: ").strip()
        if message.lower() in ("quit", "exit"):
            break
        if not message:
            continue
        try:
            print(f"Agent: {run_agent(message)}")
        except errors.APIError as e:
            # The API still failed after retries. Say so, and keep the program running.
            print(f"Agent: Sorry, the model API failed ({e.code}). Try again in a minute.")
