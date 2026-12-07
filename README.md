# Learn AI Agents

Build an AI agent from scratch in plain Python, one small step a day. No frameworks.

Each `dayN/` folder is a complete, runnable snapshot of the code for that day, with a README that explains what changed and why.

## Days

| Day | Topic | What you build |
|---|---|---|
| [Day 1](day1/) | What an agent is, and its four components: model, tools, loop, memory | A tiny agent that can list files, check disk space and tell the time |

## Planned next

- Safer tools: an allowlist, a confirmation before risky commands, `shlex` instead of `shell=True`
- Error handling: send tool failures back to the model so it can try again
- Saving history to a file so the agent remembers between runs
- Planning: have the model write a plan before it acts
- Observability: log every tool call and result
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
