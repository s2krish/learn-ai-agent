# Learn AI Agents

Build an AI agent from scratch in plain Python, one small step a day. No frameworks.

Each `dayN/` folder is a complete, runnable snapshot of the code for that day, with a README that explains what changed and why.

## Days

| Day | Topic | What you build |
|---|---|---|
| [Day 1](day1/) | What an agent is, and its four components: model, tools, loop, memory | A tiny agent that can list files, check disk space and tell the time |
| [Day 2](day2/) | Guardrails: allowlist, blocked secrets, human approval | An agent that can run shell commands, with checks that stop dangerous ones |
| [Day 3](day3/) | Step limit and error handling: failed commands, crashes, API retries | An agent that recovers from errors instead of crashing |

## Planned next

- Planning: have the model write a short plan before it starts acting
- Long-term memory: save useful facts between sessions, not just the current history
- Observability: log every tool call and result so you can see what it did
- Evals: test the agent on a fixed set of tasks and score it

## Requirements

- Python 3.10–3.13
- [Poetry](https://python-poetry.org/docs/#installation) 2.x
- A free Gemini API key from [Google AI Studio](https://aistudio.google.com)

```bash
poetry install
cp .env.example .env   # then put your key in .env
poetry run python day1/agent.py
```
