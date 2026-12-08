# Day 3: Step limit and error handling

Make the loop sturdy: when something goes wrong, the agent recovers instead of crashing.

---

## 1. Introduction

### What you'll build

Day 2's agent works when everything goes right. But commands fail, files don't exist, and APIs get busy. Today the agent handles all of that. Here's a real run:

```
You: How big is my whole disk, folder by folder? Use du on /
  > step 1: run_command {'command': 'du -h --max-depth=1 /'}
  ! failed: exit code 64                            ← macOS du has no --max-depth
  > step 2: run_command {'command': 'du -h -d 1 /'}  ← the model fixed the flag
  ! error: TimeoutExpired: ... timed out after 10 seconds
  ! API error 503, retrying in 2s (1/3)             ← Gemini was busy
  ! API error 503, retrying in 4s (2/3)
  > step 3: run_command {'command': 'df -h'}         ← the model tried another way
Agent: Here is the overall disk usage... (Running du on / takes too long.)
```

Four things went wrong, and the agent still gave a useful answer. On Day 2, the timeout alone would have crashed the program.

### Two versions

| File | What's in it | Start here if... |
|---|---|---|
| [`agent_simple.py`](agent_simple.py) | About 90 lines: two tools, one `try/except`, a step limit | You want the core idea first |
| [`agent.py`](agent.py) | Day 2's agent plus all five kinds of error handling below | You want the complete version |

In `agent_simple.py`, the whole lesson is these lines in the loop:

```python
try:
    output = FUNCTIONS[call.name](**(call.args or {}))
except Exception as e:
    output = f"ERROR: {type(e).__name__}: {e}"  # tell the model, don't crash
```

```
You: Read the file /tmp/nothing.txt
  > tool: read_file {'path': '/tmp/nothing.txt'}
  ! ERROR: FileNotFoundError: [Errno 2] No such file or directory: '/tmp/nothing.txt'
  > tool: list_files {'path': '/tmp'}
Agent: The file /tmp/nothing.txt does not exist.
```

Run it with `poetry run python day3/agent_simple.py`. The rest of this page walks through the full `agent.py`.

### What you'll learn

- Why an error should go **back to the model**, not crash the program
- The five kinds of failure an agent loop meets, and how to handle each
- When to retry, and when not to

### The key idea

> **An error is just another tool result.**

When a command fails, a person reads the error and tries something else. The model can do the same, but only if you send the error back to it. If your code crashes instead, nobody gets the chance.

---

## 2. Five things that go wrong

| # | What goes wrong | Example | What we do | In `agent.py` |
|---|---|---|---|---|
| 1 | A command fails | `head` on a missing file | Send back `FAILED (exit code 1): <error>` | `run_command()` |
| 2 | A tool crashes | timeout, unclosed quote | Catch the exception, send back `ERROR: <what happened>` | `call_tool()` |
| 3 | Unknown tool | the model invents `read_file` | Send back `ERROR: there is no tool called ...` | `call_tool()` |
| 4 | API busy | 429 rate limit, 503 overloaded | Wait 2s, 4s and retry | `call_model()` |
| 5 | Never finishes | the model keeps failing and retrying | Stop after `max_steps` | `run_agent()` |

### 1. A command fails

On Day 2, `run_command` returned `stdout + stderr` together. A failed `head` returned `No such file or directory` as if it were normal output. Now we check the exit code:

```python
if result.returncode != 0:
    return f"FAILED (exit code {result.returncode}): {result.stderr.strip()}"
```

The word `FAILED` makes it obvious to the model, and the system prompt tells it what to do: *"If a command FAILED, read the error and try a different approach."*

### 2 and 3. A tool crashes, or doesn't exist

All tool calls now go through one function, `call_tool()`:

```python
def call_tool(name, args):
    if name not in FUNCTIONS:
        return f"ERROR: there is no tool called '{name}'. Available: {list(FUNCTIONS)}"
    try:
        return FUNCTIONS[name](**args)
    except Exception as e:
        return f"ERROR: {type(e).__name__}: {e}"
```

Notice that `run_command()` itself has **no** `try/except` anymore. One catch-all in `call_tool()` covers every tool, including ones you add later.

### 4. The API is busy

Some API errors pass on their own, so it's worth waiting and trying again. Others never will:

| Code | Meaning | Retry? |
|---|---|---|
| 429 | Too many requests (free tier limit) | Yes, after a wait |
| 500, 503 | Server error or overloaded | Yes, after a wait |
| 400 | Bad request | No, it will fail the same way |
| 403 | Bad API key | No, fix the key |

`call_model()` waits 2 seconds, then 4, then gives up. Waiting longer each time is called **exponential backoff**. If it still fails, the main loop prints a friendly message and keeps the program running.

### 5. The step limit

`max_steps=5` (the same `run_agent()` parameter as Day 1) caps how many times the model is called for one question. Without it, a model that keeps failing would keep trying, and every try costs time and money. When the limit is hit, the agent says so instead of looping forever.

### Errors vs blocks

Day 2 returned `BLOCKED`, Day 3 adds `FAILED` and `ERROR`. They mean different things to the model:

| Result | Meaning | What the model should do |
|---|---|---|
| `BLOCKED` | A guardrail said no | Don't retry. Explain to the user. |
| `FAILED` | The command ran but didn't work | Read the error, try something else |
| `ERROR` | The tool itself broke | Try something else, or explain |

---

## 3. Hands-on

### 3a. Run it

```bash
poetry run python day3/agent.py
```

Try these and watch the `!` lines:

- `Show me the first lines of /tmp/nothing-here/notes.txt` (failure 1: the model usually checks the folder next)
- `How big is my whole disk, folder by folder? Use du on /` (failure 2: timeout)
- `Count the words in the file named 'my notes` (failure 5: no such file, so the model searches with `ls`, tries blocked `find` and `grep`, and hits the step limit)

### 3b. Code walkthrough

Compared with Day 2, `agent.py` changes in four places:

1. **`run_command()`** checks `returncode` and returns `FAILED ...`. Its `try/except` moved out.
2. **`call_tool()`** is new. It handles unknown tools and catches any exception.
3. **`call_model()`** is new. It wraps the API call with retries.
4. **`run_agent()`** prints the step number, so you can see how many steps a question takes.

### 3c. Exercises

1. Call `run_agent(message, max_steps=1)` in the main loop and ask a question that needs two commands. What happens?
2. Remove `"run_command"` from `FUNCTIONS` (keep it in `TOOL_DEFINITIONS`), then ask about disk space. Which failure is that?
3. In `call_tool()`, change `except Exception` to `except TimeoutError`, then ask for `du` on `/` again. Why does the program crash now? (Hint: look at the exception name in the output.)
4. Set `GEMINI_API_KEY=wrong` in `.env`. Does the agent retry? Should it?
5. Remove the "If a command FAILED..." sentence from `SYSTEM_PROMPT`. Does the model still recover from failures?

---

## Recap

- **An error is just another tool result.** Send it back to the model and let it try something else.
- Mark results clearly: `FAILED` for a failed command, `ERROR` for a broken tool, `BLOCKED` for a guardrail.
- Catch tool errors in **one place** (`call_tool()`), not in every tool.
- **Retry** only errors that can pass (429, 503), with a growing wait. Don't retry a bad request or a bad key.
- A **step limit** stops a struggling agent from looping, and spending, forever.

## Next: Day 4

Right now the agent jumps straight into running commands. On Day 4 we add **planning**: the model writes a short plan first, then follows it.
