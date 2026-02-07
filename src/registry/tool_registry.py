#!/usr/bin/env python3
"""
Ava Tool Registry - Dynamic tool management system.

Features:
- Register tools from JSON, Python modules, or directories
- Health tracking per tool (auto-disable broken tools)
- Capability-based matching with category hierarchy
- Plugin discovery from /opt/digital-justin/runtime/scripts/ and /opt/digital-justin/plugins/
- Atomic file operations for state persistence
- Thread-safe operations
"""

import json
import os
import re
import importlib
import importlib.util
import logging
import threading
import tempfile
import time
from dataclasses import dataclass, field, asdict
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional, Any, Callable

logger = logging.getLogger("ToolRegistry")

REGISTRY_DIR = Path("/opt/digital-justin/runtime/state")
REGISTRY_FILE = REGISTRY_DIR / "tool_registry_v2.json"
PLUGINS_DIR = Path("/opt/digital-justin/plugins")
SCRIPTS_DIR = Path("/opt/digital-justin/runtime/scripts")


class ToolCategory(str, Enum):
    """Hierarchical tool categories."""
    COMMUNICATION = "communication"     # email, imessage, slack
    RESEARCH = "research"               # search, scrape, analyze
    CODING = "coding"                   # write code, debug, test
    MEDIA = "media"                     # voice, image, video
    DATA = "data"                       # database, file, transform
    SYSTEM = "system"                   # health, backup, monitor
    WEB = "web"                         # browser, fetch, api
    AI = "ai"                           # llm, embeddings, vision
    FINANCE = "finance"                 # crypto, payments, invoicing
    MARKETING = "marketing"             # campaigns, social, content


class ToolHealth(str, Enum):
    """Tool health status."""
    HEALTHY = "healthy"
    DEGRADED = "degraded"       # Working but slow or intermittent
    BROKEN = "broken"           # Config issue, needs manual fix
    DISABLED = "disabled"       # Manually disabled
    UNKNOWN = "unknown"         # Not yet tested


@dataclass
class Tool:
    """A registered tool with full metadata."""
    name: str
    description: str
    category: ToolCategory
    command: str                            # Shell command template
    capabilities: List[str] = field(default_factory=list)   # What it can do
    keywords: List[str] = field(default_factory=list)       # Matching keywords
    examples: List[str] = field(default_factory=list)
    prerequisites: List[str] = field(default_factory=list)  # Required env vars, binaries
    version: str = "1.0.0"
    source: str = "manual"                  # manual, auto_created, plugin, discovered
    health: ToolHealth = ToolHealth.UNKNOWN
    failure_count: int = 0
    last_failure: str = ""
    last_success_time: float = 0
    last_failure_time: float = 0
    cooldown_until: float = 0               # Don't use until this timestamp
    enabled: bool = True
    metadata: Dict[str, Any] = field(default_factory=dict)

    def is_available(self) -> bool:
        """Check if tool is currently available for use."""
        if not self.enabled:
            return False
        if self.health in (ToolHealth.BROKEN, ToolHealth.DISABLED):
            return False
        if time.time() < self.cooldown_until:
            return False
        return True

    def to_dict(self) -> Dict:
        d = asdict(self)
        d["category"] = self.category.value
        d["health"] = self.health.value
        return d

    @classmethod
    def from_dict(cls, d: Dict) -> "Tool":
        d = dict(d)  # copy
        if "category" in d:
            try:
                d["category"] = ToolCategory(d["category"])
            except ValueError:
                d["category"] = ToolCategory.SYSTEM
        if "health" in d:
            try:
                d["health"] = ToolHealth(d["health"])
            except ValueError:
                d["health"] = ToolHealth.UNKNOWN
        # Remove unknown keys
        valid_keys = {f.name for f in Tool.__dataclass_fields__.values()}
        d = {k: v for k, v in d.items() if k in valid_keys}
        return cls(**d)


class ToolRegistry:
    """
    Central registry for all Ava tools.

    Thread-safe, file-backed, with automatic health tracking.
    """

    # Category keyword mapping for auto-classification
    CATEGORY_KEYWORDS = {
        ToolCategory.COMMUNICATION: ["email", "message", "send", "notify", "sms", "slack", "imessage"],
        ToolCategory.RESEARCH: ["search", "scrape", "find", "research", "discover", "crawl", "fetch"],
        ToolCategory.CODING: ["code", "script", "debug", "test", "build", "compile", "deploy", "git"],
        ToolCategory.MEDIA: ["voice", "speak", "image", "video", "audio", "generate", "tts", "render"],
        ToolCategory.DATA: ["database", "sql", "csv", "json", "transform", "parse", "query", "firestore"],
        ToolCategory.SYSTEM: ["health", "backup", "monitor", "disk", "memory", "process", "log", "status"],
        ToolCategory.WEB: ["browser", "http", "api", "url", "download", "upload", "playwright"],
        ToolCategory.AI: ["llm", "model", "embed", "vision", "classify", "generate", "ollama", "openrouter"],
        ToolCategory.FINANCE: ["crypto", "payment", "invoice", "wallet", "transaction", "stripe"],
        ToolCategory.MARKETING: ["campaign", "social", "post", "tweet", "reddit", "launch", "promote"],
    }

    def __init__(self):
        self._tools: Dict[str, Tool] = {}
        self._lock = threading.RLock()
        self._load()

    def _load(self):
        """Load registry from disk."""
        with self._lock:
            if REGISTRY_FILE.exists():
                try:
                    data = json.loads(REGISTRY_FILE.read_text())
                    for name, tool_data in data.get("tools", {}).items():
                        try:
                            self._tools[name] = Tool.from_dict(tool_data)
                        except Exception as e:
                            logger.warning(f"Failed to load tool '{name}': {e}")
                except (json.JSONDecodeError, KeyError) as e:
                    logger.error(f"Registry file corrupt: {e}")

            # Also load from legacy registry for backward compatibility
            legacy_file = REGISTRY_DIR / "tool_registry.json"
            if legacy_file.exists():
                try:
                    legacy_tools = json.loads(legacy_file.read_text())
                    if isinstance(legacy_tools, list):
                        for lt in legacy_tools:
                            name = lt.get("name", "")
                            if name and name not in self._tools:
                                self._tools[name] = Tool(
                                    name=name,
                                    description=lt.get("description", ""),
                                    category=self._guess_category(name, lt.get("description", "")),
                                    command=lt.get("command", ""),
                                    keywords=lt.get("when_to_use", []),
                                    examples=lt.get("examples", []),
                                    source="legacy_migration",
                                    metadata={"notes": lt.get("notes", "")},
                                )
                except Exception:
                    pass

    def _save(self):
        """Atomically save registry to disk."""
        with self._lock:
            data = {
                "version": "2.0",
                "updated_at": time.time(),
                "tool_count": len(self._tools),
                "tools": {name: tool.to_dict() for name, tool in self._tools.items()},
            }
            # Atomic write: write to temp, then rename
            REGISTRY_DIR.mkdir(parents=True, exist_ok=True)
            fd, tmp_path = tempfile.mkstemp(dir=str(REGISTRY_DIR), suffix=".json.tmp")
            try:
                with os.fdopen(fd, "w") as f:
                    json.dump(data, f, indent=2)
                os.replace(tmp_path, str(REGISTRY_FILE))
            except Exception as e:
                logger.error(f"Failed to save registry: {e}")
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass

    def _guess_category(self, name: str, description: str) -> ToolCategory:
        """Guess tool category from name and description."""
        text = f"{name} {description}".lower()
        best_cat = ToolCategory.SYSTEM
        best_score = 0
        for cat, keywords in self.CATEGORY_KEYWORDS.items():
            score = sum(1 for kw in keywords if kw in text)
            if score > best_score:
                best_score = score
                best_cat = cat
        return best_cat

    # ── Registration ──────────────────────────────────────────────

    def register(self, tool: Tool) -> bool:
        """Register a tool. Returns True if new, False if updated."""
        with self._lock:
            is_new = tool.name not in self._tools
            self._tools[tool.name] = tool
            self._save()
            logger.info(f"{'Registered' if is_new else 'Updated'} tool: {tool.name}")
            return is_new

    def unregister(self, name: str) -> bool:
        """Remove a tool from registry."""
        with self._lock:
            if name in self._tools:
                del self._tools[name]
                self._save()
                logger.info(f"Unregistered tool: {name}")
                return True
            return False

    def register_from_dict(self, d: Dict) -> bool:
        """Register a tool from a dictionary (backward compatible with old format)."""
        name = d.get("name", "")
        if not name:
            return False
        tool = Tool(
            name=name,
            description=d.get("description", ""),
            category=self._guess_category(name, d.get("description", "")),
            command=d.get("command", ""),
            keywords=d.get("when_to_use", d.get("keywords", [])),
            examples=d.get("examples", []),
            source=d.get("source", "dict"),
            metadata=d.get("metadata", {}),
        )
        return self.register(tool)

    # ── Discovery ─────────────────────────────────────────────────

    def discover_scripts(self, directory: Path = None) -> int:
        """Discover and register tool scripts from a directory.

        Looks for Python scripts with a docstring containing metadata:
        ```
        # TOOL_META: {"category": "research", "keywords": ["search", "find"]}
        ```
        """
        directory = directory or SCRIPTS_DIR
        if not directory.exists():
            return 0

        count = 0
        for script in directory.glob("*.py"):
            name = script.stem
            if name.startswith("_") or name in self._tools:
                continue

            try:
                content = script.read_text()[:2000]  # Only read header

                # Extract metadata comment
                meta = {}
                meta_match = re.search(r'#\s*TOOL_META:\s*({.*})', content)
                if meta_match:
                    try:
                        meta = json.loads(meta_match.group(1))
                    except json.JSONDecodeError:
                        pass

                # Extract docstring for description
                doc_match = re.search(r'"""(.*?)"""', content, re.DOTALL)
                description = doc_match.group(1).strip()[:200] if doc_match else f"Script: {name}"

                category_str = meta.get("category", "")
                try:
                    category = ToolCategory(category_str)
                except ValueError:
                    category = self._guess_category(name, description)

                tool = Tool(
                    name=name,
                    description=description,
                    category=category,
                    command=f"python3 {script} {{args}}",
                    keywords=meta.get("keywords", [name.replace("_", " ")]),
                    examples=[f"python3 {script} --help"],
                    source="discovered",
                    metadata={"path": str(script)},
                )
                self.register(tool)
                count += 1
            except Exception as e:
                logger.warning(f"Failed to discover {script}: {e}")

        if count:
            logger.info(f"Discovered {count} new tools from {directory}")
        return count

    def discover_plugins(self) -> int:
        """Discover tools from the plugins directory.

        Each plugin is a directory with a plugin.json manifest.
        """
        if not PLUGINS_DIR.exists():
            PLUGINS_DIR.mkdir(parents=True, exist_ok=True)
            return 0

        count = 0
        for plugin_dir in PLUGINS_DIR.iterdir():
            if not plugin_dir.is_dir():
                continue
            manifest = plugin_dir / "plugin.json"
            if not manifest.exists():
                continue

            try:
                data = json.loads(manifest.read_text())
                name = data.get("name", plugin_dir.name)
                if name in self._tools:
                    continue

                tool = Tool(
                    name=name,
                    description=data.get("description", ""),
                    category=self._guess_category(name, data.get("description", "")),
                    command=data.get("command", f"python3 {plugin_dir / 'main.py'} {{args}}"),
                    capabilities=data.get("capabilities", []),
                    keywords=data.get("keywords", []),
                    examples=data.get("examples", []),
                    prerequisites=data.get("prerequisites", []),
                    version=data.get("version", "1.0.0"),
                    source="plugin",
                    metadata={"plugin_dir": str(plugin_dir)},
                )
                self.register(tool)
                count += 1
            except Exception as e:
                logger.warning(f"Failed to load plugin {plugin_dir.name}: {e}")

        if count:
            logger.info(f"Discovered {count} plugins")
        return count

    # ── Matching ──────────────────────────────────────────────────

    def match(self, task_text: str, max_tools: int = 4,
              category: ToolCategory = None, require_available: bool = True) -> List[Tool]:
        """Find the best tools for a task.

        Scoring:
        - Exact keyword match: +3
        - Partial keyword match: +1
        - Category match: +2
        - Capability match: +2
        - Health bonus (healthy: +1, degraded: 0, others: -5)
        """
        task_lower = task_text.lower()
        task_words = set(task_lower.split())

        scored = []
        with self._lock:
            for tool in self._tools.values():
                if require_available and not tool.is_available():
                    continue
                if category and tool.category != category:
                    continue

                score = 0

                # Keyword matching
                for kw in tool.keywords:
                    kw_lower = kw.lower()
                    if kw_lower in task_lower:
                        score += 3  # Full keyword in task
                    elif any(w in kw_lower for w in task_words if len(w) > 3):
                        score += 1  # Partial word match

                # Capability matching
                for cap in tool.capabilities:
                    if cap.lower() in task_lower:
                        score += 2

                # Category bonus
                if tool.category:
                    cat_keywords = self.CATEGORY_KEYWORDS.get(tool.category, [])
                    if any(ck in task_lower for ck in cat_keywords):
                        score += 2

                # Health bonus/penalty
                if tool.health == ToolHealth.HEALTHY:
                    score += 1
                elif tool.health in (ToolHealth.BROKEN, ToolHealth.DISABLED):
                    score -= 5

                if score > 0:
                    scored.append((score, tool))

        scored.sort(key=lambda x: -x[0])
        return [tool for _, tool in scored[:max_tools]]

    def format_tools(self, tools: List[Tool]) -> str:
        """Format matched tools for LLM prompt injection."""
        if not tools:
            return ""
        lines = ["TOOLS AVAILABLE FOR THIS TASK:"]
        for t in tools:
            status = "OK" if t.is_available() else "DEGRADED"
            lines.append(f"\n### {t.name.upper()} [{status}]: {t.description}")
            lines.append(f"  Command: {t.command}")
            for ex in t.examples[:2]:
                lines.append(f"  Example: {ex}")
        return "\n".join(lines)

    # ── Health Tracking ───────────────────────────────────────────

    def record_success(self, name: str):
        """Record a successful tool use."""
        with self._lock:
            tool = self._tools.get(name)
            if tool:
                tool.failure_count = 0
                tool.last_success_time = time.time()
                tool.last_failure = ""
                tool.cooldown_until = 0
                if tool.health in (ToolHealth.DEGRADED, ToolHealth.UNKNOWN):
                    tool.health = ToolHealth.HEALTHY
                self._save()

    def record_failure(self, name: str, error: str):
        """Record a tool failure. Auto-disables after repeated failures."""
        with self._lock:
            tool = self._tools.get(name)
            if not tool:
                return

            tool.failure_count += 1
            tool.last_failure = error[:200]
            tool.last_failure_time = time.time()

            # Config/auth issues = broken quickly
            config_indicators = [
                "not accepted", "placeholder", "invalid credentials",
                "authentication", "401", "403", "not configured", "command not found"
            ]
            is_config_issue = any(ind in error.lower() for ind in config_indicators)

            if tool.failure_count >= 3 and is_config_issue:
                tool.health = ToolHealth.BROKEN
                logger.warning(f"Tool '{name}' marked BROKEN (config issue): {error[:80]}")
            elif tool.failure_count >= 5:
                tool.health = ToolHealth.BROKEN
                logger.warning(f"Tool '{name}' marked BROKEN ({tool.failure_count} failures)")
            elif tool.failure_count >= 2:
                tool.health = ToolHealth.DEGRADED
                # Exponential backoff cooldown
                tool.cooldown_until = time.time() + (60 * (2 ** min(tool.failure_count, 5)))

            self._save()

    def get_alternatives(self, name: str) -> List[Tool]:
        """Find working alternatives for a broken tool."""
        with self._lock:
            broken = self._tools.get(name)
            if not broken:
                return []
            return [
                t for t in self._tools.values()
                if t.name != name
                and t.category == broken.category
                and t.is_available()
            ]

    # ── Queries ───────────────────────────────────────────────────

    def get(self, name: str) -> Optional[Tool]:
        return self._tools.get(name)

    def list_all(self, category: ToolCategory = None) -> List[Tool]:
        with self._lock:
            tools = list(self._tools.values())
            if category:
                tools = [t for t in tools if t.category == category]
            return sorted(tools, key=lambda t: t.name)

    def list_available(self) -> List[Tool]:
        with self._lock:
            return [t for t in self._tools.values() if t.is_available()]

    def list_broken(self) -> List[Tool]:
        with self._lock:
            return [t for t in self._tools.values()
                    if t.health in (ToolHealth.BROKEN, ToolHealth.DISABLED)]

    def stats(self) -> Dict:
        with self._lock:
            by_category = {}
            by_health = {}
            for t in self._tools.values():
                cat = t.category.value
                by_category[cat] = by_category.get(cat, 0) + 1
                h = t.health.value
                by_health[h] = by_health.get(h, 0) + 1
            return {
                "total": len(self._tools),
                "available": len([t for t in self._tools.values() if t.is_available()]),
                "by_category": by_category,
                "by_health": by_health,
            }

    # ── Bulk Operations ───────────────────────────────────────────

    def refresh(self):
        """Full refresh: reload from disk, discover new tools."""
        self._load()
        self.discover_scripts()
        self.discover_plugins()

    def reset_health(self, name: str = None):
        """Reset health for a specific tool or all tools."""
        with self._lock:
            if name:
                tool = self._tools.get(name)
                if tool:
                    tool.health = ToolHealth.UNKNOWN
                    tool.failure_count = 0
                    tool.cooldown_until = 0
            else:
                for tool in self._tools.values():
                    tool.health = ToolHealth.UNKNOWN
                    tool.failure_count = 0
                    tool.cooldown_until = 0
            self._save()

    def export_report(self) -> str:
        """Generate a human-readable tool report."""
        lines = ["# Ava Tool Registry Report", f"Generated: {time.strftime('%Y-%m-%d %H:%M')}",
                 f"Total tools: {len(self._tools)}", ""]

        for cat in ToolCategory:
            tools = [t for t in self._tools.values() if t.category == cat]
            if not tools:
                continue
            lines.append(f"## {cat.value.upper()} ({len(tools)} tools)")
            for t in sorted(tools, key=lambda x: x.name):
                status = "OK" if t.is_available() else t.health.value.upper()
                lines.append(f"  - **{t.name}** [{status}]: {t.description[:80]}")
                if t.failure_count > 0:
                    lines.append(f"    Failures: {t.failure_count}, Last: {t.last_failure[:60]}")
            lines.append("")

        return "\n".join(lines)
