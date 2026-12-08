"""
Day 3 (simple version): error handling in one try/except.

The idea: when a tool fails, don't crash. Send the error back to the model
as the tool's result, and let it try something else.

Run (with GEMINI_API_KEY in your .env file):
  poetry run python day3/agent_simple.py

Try: "Read the file /tmp/nothing.txt"
"""

import os

from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")


# Tools. These can fail: a missing file raises FileNotFoundError.
def list_files(path="."):
    return "\n".join(sorted(os.listdir(path)))


def read_file(path):
    with open(path) as f:
        return f.read()[:4000]


FUNCTIONS = {"list_files": list_files, "read_file": read_file}

TOOL_DEFINITIONS = [
    {
        "name": "list_files",
        "description": "List files in a folder.",
        "parameters": {"type": "object", "properties": {"path": {"type": "string"}}},
    },
    {
        "name": "read_file",
        "description": "Read a text file.",
        "parameters": {
            "type": "object",
            "properties": {"path": {"type": "string"}},
            "required": ["path"],
        },
    },
]

config = types.GenerateContentConfig(
    system_instruction="Use the tools to answer. If a tool returns an ERROR, try another way.",
    tools=[types.Tool(function_declarations=TOOL_DEFINITIONS)],
    automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
)

history = []


def run_agent(user_message, max_steps=5):  # max_steps is the step limit
    history.append(types.Content(role="user", parts=[types.Part(text=user_message)]))

    for _ in range(max_steps):
        response = client.models.generate_content(model=MODEL, contents=history, config=config)
        history.append(response.candidates[0].content)

        if not response.function_calls:
            return response.text

        results = []
        for call in response.function_calls:
            print(f"  > tool: {call.name} {dict(call.args or {})}")

            # The whole lesson is these four lines.
            try:
                output = FUNCTIONS[call.name](**(call.args or {}))
            except Exception as e:
                output = f"ERROR: {type(e).__name__}: {e}"  # tell the model, don't crash
                print(f"  ! {output}")

            results.append(
                types.Part.from_function_response(name=call.name, response={"result": output})
            )
        history.append(types.Content(role="user", parts=results))

    return f"Stopped after {max_steps} steps."


if __name__ == "__main__":
    while (message := input("\nYou: ").strip()) not in ("quit", "exit"):
        if message:
            print(f"Agent: {run_agent(message)}")
