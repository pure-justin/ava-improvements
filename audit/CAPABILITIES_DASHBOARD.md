# Ava Capabilities Dashboard
**Generated**: 2026-02-07 10:43:53

---

## System
| Resource | Value |
|----------|-------|
| CPU | Unknown |
| Memory | 0 GB |
| Disk Total | 15Ti |
| Disk Available | 13Ti |
| macOS | 26.2 |
| Uptime | 10:43  up 5 days, 12 mins, 2 users, load averages: 1.75 1.42 1.25 |

## LLM Models
| Model | Provider | Role | Status |
|-------|----------|------|--------|
| claude-code-cli | anthropic_subscription | coding_agent | available |
| claude-haiku | openrouter | analysis | cloud |
| deepseek-chat | openrouter | coding | cloud |
| deepseek-r1:32b | ollama_local | - | available |
| gemini-2.5-flash | openrouter/direct | general | cloud |
| gemini-3-flash | openrouter | router | cloud |
| kimi-k2.5 | openrouter | brain | cloud |
| llama3.1:70b | ollama_local | - | available |
| llama3.1:8b | ollama_local | - | available |
| llama3:latest | ollama_local | - | available |
| llava:latest | ollama_local | - | available |
| moondream:latest | ollama_local | - | available |
| qwen2.5-coder:3b | ollama_local | - | available |
| qwen3:8b | ollama_local | - | available |

## API Keys: 39 configured

## MCP Servers: github, memory, filesystem, fetch

## ClawHub Skills: coding-agent-g7z, deep-research-pro, automation-workflows

## Tool Registry
- **Total tools**: 48
- **Version**: legacy

## Task Performance
- **Total tasks**: 63
- **Success rate**: 54.0%
  - SKIP abandoned: 23
  - OK completed: 34
  - RUN in_progress: 1
  - WAIT pending: 5

## Knowledge Base
- Discoveries: 67
- Evaluated: 21
- Integrated: 7
- Business ideas: 161
- Experiments: 38
- Experiment results: 14
- Marketing playbook: 19
- Campaigns: 21

## Self-Improvement Pipeline
- Pipeline runs: 0
- Improvements applied: 0
- Last run: never

## Core Architecture
```
ava_agent.py (4413 lines) - Main agent loop
  -> Brain (LLM routing: local Ollama + OpenRouter + Gemini)
  -> TaskManager (JSON-file backed task queue)
  -> ToolRouter -> ToolRegistry v2 (dynamic tool loading)
  -> ActivityLog (Firestore + local JSONL)
  -> Research Engines (AI, Monetization, Marketing)
  -> Experimentation Engine
  -> Self-Improvement Pipeline
  -> ClaudeCodeAgent (CLI subprocess)
  -> WebAgent (OpenClaw browser automation)
  -> Comms (iMessage via AppleScript)
  -> Voice (ElevenLabs TTS)
```

## Improvement Roadmap
1. [DONE] Tool Registry v2 with dynamic loading
2. [DONE] Self-Improvement Pipeline (evaluate/improve/test/deploy)
3. [DONE] Capabilities Dashboard
4. [DONE] OpenClaw gateway + ClawHub skills
5. [TODO] Extract ava_agent.py into modules
6. [TODO] Add async operations for parallel execution
7. [TODO] Improve JSON parsing in Brain
8. [TODO] Add atomic file I/O across all state files
9. [TODO] LLM-based content safety (beyond regex)
10. [TODO] Watchdog + heartbeat monitoring