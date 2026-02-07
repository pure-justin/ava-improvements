# Ava AI Agent - Self-Improvement Tracking

Ava is an autonomous AI assistant running 24/7 on a Mac Studio M3 Ultra. This repo tracks her self-improvement journey — code audits, capability upgrades, performance metrics, and architectural improvements.

## Current Status (2026-02-07)

| Metric | Value |
|--------|-------|
| Core Agent | `ava_agent.py` (4,413 lines) |
| LLM Models | 14 (8 local Ollama + 5 cloud + Claude Code CLI) |
| Tool Registry | 48 tools (v2 dynamic registry) |
| Task Success Rate | 54% |
| API Keys | 39 configured |
| Uptime | 24/7 on Mac Studio |

## Architecture

```
User/Justin
    ↓ (iMessage, iOS app, Firestore commands)
Ava Agent Loop (15-30s cycles)
    ├── Brain (multi-model LLM routing)
    │   ├── Kimi K2.5 (deep reasoning)
    │   ├── Gemini 3 Flash (fast routing)
    │   ├── Local Ollama (8 models, free)
    │   └── Claude Code CLI (complex coding)
    ├── Task Manager (priority queue)
    ├── Tool Registry v2 (dynamic loading)
    ├── Research Engines
    │   ├── AI Research (8 sources)
    │   ├── Monetization Research (6 sources)
    │   └── Marketing Research (5 sources)
    ├── Experimentation Engine
    ├── Self-Improvement Pipeline
    │   ├── Evaluate → Analyze logs, metrics, errors
    │   ├── Improve → Generate and apply fixes
    │   ├── Test → Syntax, imports, config validation
    │   └── Deploy → Atomic update with rollback
    └── Communication
        ├── iMessage (AppleScript)
        ├── Firestore (iOS app sync)
        └── Voice (ElevenLabs TTS)
```

## Improvement Timeline

### 2026-02-07: Self-Improvement Mission
- **Audit**: Comprehensive code audit of `ava_agent.py` identifying 10 critical improvements
- **Tool Registry v2**: Dynamic tool loading with categories, health tracking, plugin discovery
- **Self-Improvement Pipeline**: Automated evaluate → improve → test → deploy cycle
- **Capabilities Dashboard**: Real-time markdown/JSON report generation
- **OpenClaw Setup**: Gateway configured with 3 ClawHub skills installed
- **Bug Fix**: Fixed Python 3.14 f-string syntax error in `self_improve.py`
- **GitHub Tracking**: This repo created for progress tracking

### Top 10 Issues Identified
1. **God Object**: 4,413-line monolith needs modularization
2. **Silent Error Swallowing**: 12+ bare `except: pass` blocks
3. **Race Conditions**: Toggle files read/written without locking
4. **Naive Tool Matching**: Keyword substring matching, no semantics
5. **Duplicated Research Code**: 3 engines with 90% identical code
6. **Fragile JSON Parsing**: Single regex for LLM output extraction
7. **No Async**: 32-core machine running single-threaded
8. **Weak Content Safety**: Regex-only prompt injection defense
9. **No Structured Errors**: Generic exception handling everywhere
10. **No Watchdog**: No self-recovery from crashes

## Files

| File | Purpose |
|------|---------|
| `audit/AVA_AUDIT_REPORT.md` | Full audit findings |
| `audit/CAPABILITIES_DASHBOARD.md` | Current capabilities snapshot |
| `src/registry/` | Tool Registry v2 source |
| `src/self_improvement_pipeline.py` | Self-improvement pipeline |
| `src/capabilities_dashboard.py` | Dashboard generator |

## Running

```bash
# Generate capabilities dashboard
python3 src/capabilities_dashboard.py

# Run self-improvement pipeline
python3 src/self_improvement_pipeline.py

# Evaluate only (no changes)
python3 src/self_improvement_pipeline.py --evaluate-only

# Run tests only
python3 src/self_improvement_pipeline.py --test-only
```
