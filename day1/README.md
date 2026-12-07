# Day 1: Your first AI agent

Build a small AI agent in plain Python. No framework, no magic, about 150 lines.

---

## 1. Introduction

### What you'll build

A command-line agent that can look at your computer and answer questions about it:

```
You: What time is it, and how full is my main disk?
  > tool: current_time {}
  > tool: disk_usage {}
Agent: It is currently December 7, 2026, at 8:44 PM.
       Your main disk (/) has 745Gi total, with 380Gi available (5% used).
```

Nobody told the agent to call `current_time` and `disk_usage`. It worked that out from your question.

### What you'll learn

- What an AI agent is, and how it differs from a chatbot
- The four components every agent is built from
- How to write a working agent yourself, using a free API key

### What you need

- Python 3.10–3.13 and [Poetry](https://python-poetry.org/docs/#installation)
- A Google account, for the free API key
- About 30 minutes

### What is an AI agent?

> **An AI agent is a program that runs in a loop, using an LLM that chooses which tools to use to complete the task.**

The key word is **chooses**. A normal program follows steps you wrote. In an agent, the model decides the next step based on what it sees.

### Chatbot vs agent

| | Chatbot | Agent |
|---|---|---|
| What it does | Answers from what it already knows | Takes actions to find out, then answers |
| "How full is my disk?" | Guesses, or says it can't know | Runs `df -h` and reads the result |
| Steps | One question, one answer | As many steps as the task needs |

---

## 2. The four components of an agent

Every agent, from this small one up to large coding agents, is built from the same four components.

| Component | What it is | In `agent.py` |
|---|---|---|
| **1. Model (LLM)** | The "brain". You call it through its API, and it decides what to do next. | `client`, `MODEL` |
| **2. Tools** | Plain Python functions the model can ask you to run. | `list_files`, `disk_usage`, `current_time` |
| **3. Loop** | Call the model, run the tool it asks for, send back the result, and repeat until it answers. | `run_agent()` |
| **4. Memory (history)** | The list of messages so far, sent with every call. The model itself remembers nothing between calls. | `history` |

There's also a helpful extra, the **system prompt**: standing instructions that tell the model its role and rules, such as "Use the tools to check facts before you answer." It isn't required, but it makes a big difference.

Other courses describe the loop as **Think → Act → Observe**: the model *thinks* about what to do, your code *acts* by running the tool, and the model *observes* the result.

### How one question flows

```
You: "How much disk space do I have?"
  │
  ▼
1. Your code sends: history + tool list → Model
2. Model replies: "please call disk_usage()"     ← the model does NOT run it
3. Your code runs disk_usage() on your machine
4. Your code sends the output back → Model
5. Model replies in plain text → loop ends
  │
  ▼
Agent: "You have 380 GB free out of 745 GB."
```

> **The key idea:** the model decides **what** to run, and your code is what **runs** it. The model never touches your computer. That's what keeps you in control.

---

## 3. Hands-on

### 3a. Get a free Gemini API key

1. Go to [Google AI Studio](https://aistudio.google.com) and sign in with your Google account.
2. Click **Get API key** in the left sidebar (it's often near the bottom).
3. Click **Create API key**. If it asks for a Google Cloud project, pick one or let it create one.
4. Copy the key.

The free tier needs no credit card. It has rate limits, but they're plenty for this lesson.

Now save the key in a `.env` file at the root of the repo:

```bash
cp .env.example .env
```

Open `.env` and paste your key:

```
GEMINI_API_KEY=paste-your-key-here
```

> **Keep your key secret.** `.env` is in `.gitignore`, so it won't be committed. Never paste a key into your code, a screenshot or a public repo. A leaked key can burn through a month's budget in a couple of hours. In Google Cloud Console you can also restrict the key to the Gemini API only and set a quota, so a leak can't do much damage.

### 3b. Install and run

From the repo root:

```bash
poetry install
poetry run python day1/agent.py
```

Try these questions:

- `How much disk space do I have?`
- `What's in my home folder?`
- `What time is it?`
- `What files are in /tmp, and is my disk more than half full?` (this one needs two tools)
- `What did I just ask you?` (this one tests the memory)

Watch the `> tool:` lines. Each one is a moment where the model asked your code to run something. Type `quit` to exit.

### 3c. Code walkthrough

Open [`agent.py`](agent.py) and find each component.

**1. Model.** The `client` is created with your API key, and `MODEL` picks which Gemini model to use. `SYSTEM_PROMPT` holds the standing instructions.

```python
client = genai.Client(api_key=API_KEY)
MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
```

**2. Tools.** Each tool has two sides:

- **What your code runs:** an ordinary Python function, like `disk_usage()`, which runs `df -h`. The `FUNCTIONS` dictionary maps each tool name to its function.
- **What the model sees:** an entry in `TOOL_DEFINITIONS` with a name, a description and the inputs. The model picks a tool only from these, so a clear description matters.

```python
{
    "name": "disk_usage",
    "description": "Show how much disk space is used and free.",
}
```

**3. Loop.** `run_agent()` is the heart of the agent:

```python
for _ in range(max_steps):
    response = client.models.generate_content(model=MODEL, contents=history, config=config)
    history.append(response.candidates[0].content)

    if not response.function_calls:      # no tool asked for: the model has answered
        return response.text

    for call in response.function_calls:  # run each tool the model asked for
        output = FUNCTIONS[call.name](**call.args)
        ...                               # add the result to the history
```

`max_steps` is a safety net that stops the agent looping forever.

**4. Memory.** `history` is just a Python list. Your message, the model's tool requests and the tool results all go into it, and the whole list is sent with every call. Restart the program and the agent forgets everything.

> **Why `automatic_function_calling` is disabled:** the Gemini SDK can run your tools for you. We turn that off so the loop is visible. In this course you write the loop yourself.

### 3d. Exercises

1. Add a tool `count_files(path)` that returns how many files are in a folder. You need to add the function, a `FUNCTIONS` entry and a `TOOL_DEFINITIONS` entry.
2. Print `len(history)` after each answer and watch it grow.
3. Change one tool description to something vague, like `"Does stuff."`. Does the model still pick it?
4. Ask something no tool can answer, like "What's the weather?". What does the agent do?
5. Remove `disk_usage` from `FUNCTIONS` and `TOOL_DEFINITIONS`, then ask about disk space. What happens?

### 3e. Troubleshooting

| Error | Cause | Fix |
|---|---|---|
| `Add GEMINI_API_KEY=your-key to the .env file first` | No key found | Create `.env` from `.env.example` and paste your key (step 3a). |
| `400 INVALID_ARGUMENT ... API key not valid` | The key is wrong or has extra spaces or quotes | Copy the key again from AI Studio. |
| `404 NOT_FOUND ... model ... is no longer available` | Google retired the model | Set `GEMINI_MODEL=` in `.env` to a model listed in AI Studio. |
| `429 RESOURCE_EXHAUSTED` | You hit the free tier's rate limit | Wait a minute and try again. |
| `poetry install` fails building `cryptography` or another package | No prebuilt package for your Python version | Use Python 3.10–3.13 (`poetry env use python3.12`). |

---

## Recap

- An **AI agent** is a program that runs in a loop, using an LLM that chooses which tools to use to complete the task.
- It has four **components**: model, tools, loop and memory.
- The model only **decides**. Your code **runs** the tools, which keeps you in control.

## Next: Day 2

Today's tools are safe because each one does a single, read-only thing. On Day 2 we give the agent a more powerful tool, one that can run any shell command, and add **guardrails** so it can't run something dangerous like `rm`.
