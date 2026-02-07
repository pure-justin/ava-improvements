#!/usr/bin/env python3
"""
Ava Capabilities Dashboard

Generates a comprehensive report of Ava's current capabilities,
performance metrics, tool health, and improvement history.

Output formats: terminal, markdown, JSON
"""

import json
import os
import sys
import time
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any

AGENT_ROOT = Path("/opt/digital-justin")
STATE_DIR = AGENT_ROOT / "runtime" / "state"
REPORTS_DIR = AGENT_ROOT / "runtime" / "reports"


def get_system_info() -> Dict:
    """Gather system hardware/software info."""
    info = {}
    try:
        result = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"],
                               capture_output=True, text=True, timeout=5)
        info["cpu"] = result.stdout.strip()
    except Exception:
        info["cpu"] = "Unknown"

    try:
        result = subprocess.run(["sysctl", "-n", "hw.memsize"],
                               capture_output=True, text=True, timeout=5)
        mem_bytes = int(result.stdout.strip())
        info["memory_gb"] = round(mem_bytes / (1024**3))
    except Exception:
        info["memory_gb"] = 0

    try:
        result = subprocess.run(["df", "-h", "/"],
                               capture_output=True, text=True, timeout=5)
        lines = result.stdout.strip().split("\n")
        if len(lines) > 1:
            parts = lines[1].split()
            info["disk_total"] = parts[1] if len(parts) > 1 else "?"
            info["disk_available"] = parts[3] if len(parts) > 3 else "?"
    except Exception:
        pass

    try:
        result = subprocess.run(["sw_vers", "-productVersion"],
                               capture_output=True, text=True, timeout=5)
        info["macos_version"] = result.stdout.strip()
    except Exception:
        pass

    try:
        result = subprocess.run(["uptime"],
                               capture_output=True, text=True, timeout=5)
        info["uptime"] = result.stdout.strip()
    except Exception:
        pass

    return info


def get_llm_capabilities() -> Dict:
    """Check available LLM models and their status."""
    models = {}

    # Check Ollama
    try:
        result = subprocess.run(
            ["curl", "-s", "http://localhost:11434/api/tags"],
            capture_output=True, text=True, timeout=10,
        )
        if result.returncode == 0:
            data = json.loads(result.stdout)
            for m in data.get("models", []):
                name = m.get("name", "")
                size = m.get("size", 0)
                models[name] = {
                    "provider": "ollama_local",
                    "size_gb": round(size / (1024**3), 1),
                    "status": "available",
                }
    except Exception:
        pass

    # Cloud models (from Brain.LLM_MODELS config)
    cloud_models = {
        "kimi-k2.5": {"provider": "openrouter", "role": "brain"},
        "gemini-3-flash": {"provider": "openrouter", "role": "router"},
        "gemini-2.5-flash": {"provider": "openrouter/direct", "role": "general"},
        "deepseek-chat": {"provider": "openrouter", "role": "coding"},
        "claude-haiku": {"provider": "openrouter", "role": "analysis"},
    }
    for name, info in cloud_models.items():
        if name not in models:
            models[name] = {**info, "status": "cloud"}

    # Claude Code CLI
    try:
        result = subprocess.run(
            ["/opt/homebrew/bin/claude", "--version"],
            capture_output=True, text=True, timeout=10,
        )
        if result.returncode == 0:
            models["claude-code-cli"] = {
                "provider": "anthropic_subscription",
                "version": result.stdout.strip(),
                "role": "coding_agent",
                "status": "available",
            }
    except Exception:
        pass

    return models


def get_tool_stats() -> Dict:
    """Get tool registry statistics."""
    # Try v2 first, then legacy
    for registry_file in [STATE_DIR / "tool_registry_v2.json", STATE_DIR / "tool_registry.json"]:
        if registry_file.exists():
            try:
                data = json.loads(registry_file.read_text())
                if isinstance(data, dict) and "tools" in data:
                    tools = data["tools"]
                    by_health = {}
                    by_category = {}
                    for name, t in tools.items():
                        h = t.get("health", "unknown")
                        by_health[h] = by_health.get(h, 0) + 1
                        c = t.get("category", "system")
                        by_category[c] = by_category.get(c, 0) + 1
                    return {
                        "total": len(tools),
                        "by_health": by_health,
                        "by_category": by_category,
                        "version": "v2",
                    }
                elif isinstance(data, list):
                    return {"total": len(data), "version": "legacy"}
            except Exception:
                continue
    return {"total": 0}


def get_task_stats() -> Dict:
    """Get task completion statistics."""
    tasks_file = STATE_DIR / "agent_tasks.json"
    if not tasks_file.exists():
        return {"total": 0}

    try:
        tasks = json.loads(tasks_file.read_text())
        by_status = {}
        for t in tasks:
            s = t.get("status", "unknown")
            by_status[s] = by_status.get(s, 0) + 1
        total = len(tasks)
        completed = by_status.get("completed", 0)
        return {
            "total": total,
            "by_status": by_status,
            "success_rate": round(completed / total * 100, 1) if total else 0,
        }
    except Exception:
        return {"total": 0}


def get_knowledge_stats() -> Dict:
    """Get knowledge base statistics."""
    knowledge_file = STATE_DIR / "ai_knowledge.json"
    if not knowledge_file.exists():
        return {}

    try:
        data = json.loads(knowledge_file.read_text())
        return {
            "discoveries": len(data.get("discoveries", [])),
            "evaluated": len(data.get("evaluated", [])),
            "integrated": len(data.get("integrated", [])),
            "business_ideas": len(data.get("business_ideas", [])),
            "experiments": len(data.get("experiments", [])),
            "experiment_results": len(data.get("experiment_results", [])),
            "marketing_playbook": len(data.get("marketing_playbook", [])),
            "campaigns": len(data.get("campaigns", [])),
        }
    except Exception:
        return {}


def get_api_keys_count() -> int:
    """Count available API keys."""
    env_file = AGENT_ROOT / "runtime" / ".env"
    if not env_file.exists():
        return 0
    try:
        lines = env_file.read_text().splitlines()
        return sum(1 for l in lines if "=" in l and not l.startswith("#") and l.strip())
    except Exception:
        return 0


def get_mcp_servers() -> List[str]:
    """List configured MCP servers."""
    mcp_file = AGENT_ROOT / "mcp-config.json"
    if not mcp_file.exists():
        return []
    try:
        data = json.loads(mcp_file.read_text())
        return list(data.get("mcpServers", {}).keys())
    except Exception:
        return []


def get_installed_skills() -> List[str]:
    """List installed ClawHub skills."""
    skills_dir = Path.home() / ".openclaw" / "workspace" / "skills"
    if not skills_dir.exists():
        return []
    return [d.name for d in skills_dir.iterdir() if d.is_dir()]


def get_pipeline_stats() -> Dict:
    """Get self-improvement pipeline statistics."""
    pipeline_file = STATE_DIR / "pipeline_state.json"
    if not pipeline_file.exists():
        return {"runs": 0}
    try:
        return json.loads(pipeline_file.read_text())
    except Exception:
        return {"runs": 0}


def generate_markdown_dashboard() -> str:
    """Generate a full markdown capabilities dashboard."""
    system = get_system_info()
    models = get_llm_capabilities()
    tools = get_tool_stats()
    tasks = get_task_stats()
    knowledge = get_knowledge_stats()
    api_count = get_api_keys_count()
    mcp_servers = get_mcp_servers()
    skills = get_installed_skills()
    pipeline = get_pipeline_stats()

    lines = [
        "# Ava Capabilities Dashboard",
        f"**Generated**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "---",
        "",
        "## System",
        f"| Resource | Value |",
        f"|----------|-------|",
        f"| CPU | {system.get('cpu', 'N/A')} |",
        f"| Memory | {system.get('memory_gb', '?')} GB |",
        f"| Disk Total | {system.get('disk_total', '?')} |",
        f"| Disk Available | {system.get('disk_available', '?')} |",
        f"| macOS | {system.get('macos_version', '?')} |",
        f"| Uptime | {system.get('uptime', '?')} |",
        "",
        "## LLM Models",
        "| Model | Provider | Role | Status |",
        "|-------|----------|------|--------|",
    ]

    for name, info in sorted(models.items()):
        lines.append(
            f"| {name} | {info.get('provider', '?')} | "
            f"{info.get('role', '-')} | {info.get('status', '?')} |"
        )

    lines.extend([
        "",
        f"## API Keys: {api_count} configured",
        "",
        f"## MCP Servers: {', '.join(mcp_servers) if mcp_servers else 'None'}",
        "",
        f"## ClawHub Skills: {', '.join(skills) if skills else 'None'}",
        "",
        "## Tool Registry",
        f"- **Total tools**: {tools.get('total', 0)}",
        f"- **Version**: {tools.get('version', 'unknown')}",
    ])

    if tools.get("by_health"):
        lines.append("- **By health**:")
        for h, count in sorted(tools["by_health"].items()):
            lines.append(f"  - {h}: {count}")

    if tools.get("by_category"):
        lines.append("- **By category**:")
        for c, count in sorted(tools["by_category"].items()):
            lines.append(f"  - {c}: {count}")

    lines.extend([
        "",
        "## Task Performance",
        f"- **Total tasks**: {tasks.get('total', 0)}",
        f"- **Success rate**: {tasks.get('success_rate', 0)}%",
    ])
    if tasks.get("by_status"):
        for s, count in sorted(tasks["by_status"].items()):
            emoji = {"completed": "OK", "failed": "FAIL", "pending": "WAIT",
                    "abandoned": "SKIP", "in_progress": "RUN"}.get(s, "?")
            lines.append(f"  - {emoji} {s}: {count}")

    if knowledge:
        lines.extend([
            "",
            "## Knowledge Base",
            f"- Discoveries: {knowledge.get('discoveries', 0)}",
            f"- Evaluated: {knowledge.get('evaluated', 0)}",
            f"- Integrated: {knowledge.get('integrated', 0)}",
            f"- Business ideas: {knowledge.get('business_ideas', 0)}",
            f"- Experiments: {knowledge.get('experiments', 0)}",
            f"- Experiment results: {knowledge.get('experiment_results', 0)}",
            f"- Marketing playbook: {knowledge.get('marketing_playbook', 0)}",
            f"- Campaigns: {knowledge.get('campaigns', 0)}",
        ])

    lines.extend([
        "",
        "## Self-Improvement Pipeline",
        f"- Pipeline runs: {pipeline.get('runs', 0)}",
        f"- Improvements applied: {pipeline.get('improvements_applied', 0)}",
        f"- Last run: {pipeline.get('last_run', 'never')}",
        "",
        "## Core Architecture",
        "```",
        "ava_agent.py (4413 lines) - Main agent loop",
        "  -> Brain (LLM routing: local Ollama + OpenRouter + Gemini)",
        "  -> TaskManager (JSON-file backed task queue)",
        "  -> ToolRouter -> ToolRegistry v2 (dynamic tool loading)",
        "  -> ActivityLog (Firestore + local JSONL)",
        "  -> Research Engines (AI, Monetization, Marketing)",
        "  -> Experimentation Engine",
        "  -> Self-Improvement Pipeline",
        "  -> ClaudeCodeAgent (CLI subprocess)",
        "  -> WebAgent (OpenClaw browser automation)",
        "  -> Comms (iMessage via AppleScript)",
        "  -> Voice (ElevenLabs TTS)",
        "```",
        "",
        "## Improvement Roadmap",
        "1. [DONE] Tool Registry v2 with dynamic loading",
        "2. [DONE] Self-Improvement Pipeline (evaluate/improve/test/deploy)",
        "3. [DONE] Capabilities Dashboard",
        "4. [DONE] OpenClaw gateway + ClawHub skills",
        "5. [TODO] Extract ava_agent.py into modules",
        "6. [TODO] Add async operations for parallel execution",
        "7. [TODO] Improve JSON parsing in Brain",
        "8. [TODO] Add atomic file I/O across all state files",
        "9. [TODO] LLM-based content safety (beyond regex)",
        "10. [TODO] Watchdog + heartbeat monitoring",
    ])

    return "\n".join(lines)


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Ava Capabilities Dashboard")
    parser.add_argument("--format", choices=["markdown", "json", "terminal"], default="terminal")
    parser.add_argument("--output", "-o", help="Save to file")
    args = parser.parse_args()

    if args.format == "json":
        data = {
            "timestamp": datetime.now().isoformat(),
            "system": get_system_info(),
            "llm_models": get_llm_capabilities(),
            "tools": get_tool_stats(),
            "tasks": get_task_stats(),
            "knowledge": get_knowledge_stats(),
            "api_keys": get_api_keys_count(),
            "mcp_servers": get_mcp_servers(),
            "claw_skills": get_installed_skills(),
            "pipeline": get_pipeline_stats(),
        }
        output = json.dumps(data, indent=2)
    else:
        output = generate_markdown_dashboard()

    if args.output:
        Path(args.output).write_text(output)
        print(f"Dashboard saved to {args.output}")
    else:
        print(output)


if __name__ == "__main__":
    main()
