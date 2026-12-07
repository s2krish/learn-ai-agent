"""
Day 1: a very small AI agent in plain Python.

An agent has four parts:
  1. LLM      - the model we call through its API (Gemini here)
  2. Tools    - plain Python functions the model can ask us to run
  3. Loop     - call the model, run the tool it asks for, send the result back, repeat
  4. History  - the list of messages, sent with every call (the agent's memory)

Run (with GEMINI_API_KEY in your .env file):
  poetry run python day1/agent.py
"""

import os
import subprocess
from datetime import datetime

from dotenv import load_dotenv
from google import genai
from google.genai import types

# Load variables from the .env file (if there is one) into the environment.
load_dotenv()

# ---------------------------------------------------------------------------
# 1. LLM
# ---------------------------------------------------------------------------
# Pass the API key to the client. We read it from an environment variable
# so the key never ends up in the code (or in git).
API_KEY = os.environ.get("GEMINI_API_KEY")
if not API_KEY:
    raise SystemExit("Add GEMINI_API_KEY=your-key to the .env file first (see .env.example).")

client = genai.Client(api_key=API_KEY)
MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")

SYSTEM_PROMPT = (
    "You are a helpful assistant running on the user's computer. "
    "Use the tools to check facts before you answer. Keep answers short."
)


# ---------------------------------------------------------------------------
# 2. Tools
# ---------------------------------------------------------------------------
# Each tool is an ordinary Python function. The model never runs these itself.
# It only asks for one by name, and our code decides to run it.

def list_files(path="."):
    """Run `ls -lh <path>` and return the output."""
    result = subprocess.run(["ls", "-lh", path], capture_output=True, text=True)
    return result.stdout or result.stderr


def disk_usage():
    """Run `df -h` and return the output."""
    result = subprocess.run(["df", "-h"], capture_output=True, text=True)
    return result.stdout or result.stderr


def current_time():
    """Return the current date and time."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# Map each tool name to the function that runs it.
FUNCTIONS = {
    "list_files": list_files,
    "disk_usage": disk_usage,
    "current_time": current_time,
}

# What the model sees: a name, a description and the inputs.
# Good descriptions matter: they are how the model picks a tool.
TOOL_DEFINITIONS = [
    {
        "name": "list_files",
        "description": "List files and folders in a directory.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Directory to list, e.g. /var or ."},
            },
        },
    },
    {
        "name": "disk_usage",
        "description": "Show how much disk space is used and free.",
    },
    {
        "name": "current_time",
        "description": "Get the current date and time.",
    },
]

config = types.GenerateContentConfig(
    system_instruction=SYSTEM_PROMPT,
    tools=[types.Tool(function_declarations=TOOL_DEFINITIONS)],
    # The SDK can run Python functions for us automatically.
    # We turn that off so we can see (and write) the loop ourselves.
    automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
)


# ---------------------------------------------------------------------------
# 4. History
# ---------------------------------------------------------------------------
# Just a Python list. The model remembers nothing between calls,
# so we send the whole list every time.
history = []


# ---------------------------------------------------------------------------
# 3. Loop
# ---------------------------------------------------------------------------
def run_agent(user_message, max_steps=5):
    history.append(types.Content(role="user", parts=[types.Part(text=user_message)]))

    for _ in range(max_steps):
        response = client.models.generate_content(
            model=MODEL, contents=history, config=config
        )
        # Save the model's reply (text or tool request) in the history.
        history.append(response.candidates[0].content)

        # No tool requested: the model answered in plain text. We're done.
        if not response.function_calls:
            return response.text

        # The model asked for one or more tools. Run them and send results back.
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
    print("Day 1 agent. Type a question, or 'quit' to exit.")
    while True:
        message = input("\nYou: ").strip()
        if message.lower() in ("quit", "exit"):
            break
        if message:
            print(f"Agent: {run_agent(message)}")
