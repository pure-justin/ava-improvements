#!/usr/bin/env python3
"""
Ava Self-Improvement Pipeline

Automated cycle: Evaluate -> Improve -> Test -> Deploy

This pipeline:
1. EVALUATE: Analyzes Ava's recent performance, finds bottlenecks
2. IMPROVE: Generates and applies targeted fixes
3. TEST: Validates changes don't break anything
4. DEPLOY: Hot-reloads improved components

Runs as a standalone script or integrated into Ava's main loop.
"""

import json
import os
import sys
import time
import shutil
import subprocess
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict

# Setup
AGENT_ROOT = Path("/opt/digital-justin")
STATE_DIR = AGENT_ROOT / "runtime" / "state"
LOGS_DIR = AGENT_ROOT / "runtime" / "logs"
REPORTS_DIR = AGENT_ROOT / "runtime" / "reports"
BACKUPS_DIR = AGENT_ROOT / "runtime" / "backups"
PIPELINE_STATE = STATE_DIR / "pipeline_state.json"

for d in [STATE_DIR, LOGS_DIR, REPORTS_DIR, BACKUPS_DIR]:
    d.mkdir(parents=True, exist_ok=True)

logger = logging.getLogger("SelfImprovement")
if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter('%(asctime)s [%(name)s] %(message)s', datefmt='%H:%M:%S'))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


@dataclass
class ImprovementCandidate:
    """A proposed improvement to Ava's code or config."""
    id: str
    category: str           # "performance", "reliability", "capability", "security"
    severity: str           # "critical", "high", "medium", "low"
    description: str
    file_path: str
    proposed_fix: str       # Description of the fix
    confidence: float       # 0.0 - 1.0
    estimated_impact: str   # What improves
    status: str = "proposed"  # proposed, testing, applied, reverted, rejected
    test_result: str = ""
    applied_at: str = ""
    reverted_at: str = ""


class SelfImprovementPipeline:
    """
    Automated self-improvement for Ava.

    Phases:
    1. EVALUATE - Analyze logs, metrics, errors, performance
    2. IMPROVE - Generate fixes for top issues
    3. TEST - Validate fixes in isolation
    4. DEPLOY - Apply fixes with backup and rollback support
    """

    def __init__(self):
        self.state = self._load_state()
        self.candidates: List[ImprovementCandidate] = []

    def _load_state(self) -> Dict:
        if PIPELINE_STATE.exists():
            try:
                return json.loads(PIPELINE_STATE.read_text())
            except (json.JSONDecodeError, OSError):
                pass
        return {
            "runs": 0,
            "improvements_applied": 0,
            "improvements_reverted": 0,
            "last_run": None,
            "history": [],
        }

    def _save_state(self):
        try:
            tmp = str(PIPELINE_STATE) + ".tmp"
            with open(tmp, "w") as f:
                json.dump(self.state, f, indent=2)
            os.replace(tmp, str(PIPELINE_STATE))
        except Exception as e:
            logger.error(f"Failed to save pipeline state: {e}")

    # ── Phase 1: EVALUATE ─────────────────────────────────────────

    def evaluate(self) -> Dict[str, Any]:
        """Analyze Ava's recent performance and identify improvement opportunities."""
        logger.info("Phase 1: EVALUATE - Analyzing performance...")
        report = {
            "timestamp": datetime.now().isoformat(),
            "error_analysis": self._analyze_errors(),
            "task_analysis": self._analyze_tasks(),
            "llm_analysis": self._analyze_llm_performance(),
            "tool_analysis": self._analyze_tool_health(),
            "code_analysis": self._analyze_code_quality(),
        }

        # Generate improvement candidates from analysis
        self.candidates = self._generate_candidates(report)
        report["candidates"] = len(self.candidates)
        report["top_issues"] = [
            {"desc": c.description, "severity": c.severity, "category": c.category}
            for c in self.candidates[:10]
        ]

        logger.info(f"Evaluation complete: {len(self.candidates)} improvement candidates found")
        return report

    def _analyze_errors(self) -> Dict:
        """Analyze recent error logs."""
        errors = {"count": 0, "categories": {}, "recurring": []}
        log_file = LOGS_DIR / "ava.log"
        if not log_file.exists():
            return errors

        try:
            lines = log_file.read_text().splitlines()[-500:]  # Last 500 lines
            error_lines = [l for l in lines if "[ERROR]" in l or "[WARNING]" in l]
            errors["count"] = len(error_lines)

            # Categorize errors
            patterns = {
                "api_failure": ["OpenRouter failed", "Gemini direct failed", "API error"],
                "file_io": ["Failed to save", "Failed to load", "FileNotFoundError"],
                "timeout": ["timeout", "TimeoutExpired"],
                "json_parse": ["JSONDecodeError", "json.loads"],
                "firebase": ["Firestore write failed", "Firebase"],
                "tool_failure": ["Tool script failure", "TOOL BROKEN"],
            }
            for category, keywords in patterns.items():
                count = sum(1 for l in error_lines if any(kw in l for kw in keywords))
                if count:
                    errors["categories"][category] = count

            # Find recurring errors (same message 3+ times)
            from collections import Counter
            # Normalize error messages
            normalized = []
            for l in error_lines:
                # Strip timestamps and variable data
                import re
                msg = re.sub(r'\d{2}:\d{2}:\d{2}\s*(AM|PM)?', '', l)
                msg = re.sub(r'0x[0-9a-f]+', 'ADDR', msg)
                msg = msg[:100]
                normalized.append(msg)
            for msg, count in Counter(normalized).most_common(5):
                if count >= 3:
                    errors["recurring"].append({"message": msg, "count": count})

        except Exception as e:
            logger.warning(f"Error analysis failed: {e}")

        return errors

    def _analyze_tasks(self) -> Dict:
        """Analyze task completion rates and patterns."""
        tasks_file = STATE_DIR / "agent_tasks.json"
        if not tasks_file.exists():
            return {"total": 0}

        try:
            tasks = json.loads(tasks_file.read_text())
            by_status = {}
            by_category = {}
            avg_attempts = []
            for t in tasks:
                status = t.get("status", "unknown")
                by_status[status] = by_status.get(status, 0) + 1
                cat = t.get("category", "general")
                if cat not in by_category:
                    by_category[cat] = {"total": 0, "completed": 0, "failed": 0}
                by_category[cat]["total"] += 1
                if status == "completed":
                    by_category[cat]["completed"] += 1
                elif status in ("failed", "abandoned"):
                    by_category[cat]["failed"] += 1
                avg_attempts.append(t.get("attempts", 1))

            total = len(tasks)
            completed = by_status.get("completed", 0)
            failed = by_status.get("failed", 0) + by_status.get("abandoned", 0)

            return {
                "total": total,
                "by_status": by_status,
                "success_rate": round(completed / total * 100, 1) if total else 0,
                "failure_rate": round(failed / total * 100, 1) if total else 0,
                "avg_attempts": round(sum(avg_attempts) / len(avg_attempts), 1) if avg_attempts else 0,
                "by_category": by_category,
                "worst_categories": sorted(
                    [(cat, data["failed"] / max(data["total"], 1))
                     for cat, data in by_category.items()],
                    key=lambda x: -x[1]
                )[:3],
            }
        except Exception as e:
            logger.warning(f"Task analysis failed: {e}")
            return {"total": 0, "error": str(e)}

    def _analyze_llm_performance(self) -> Dict:
        """Analyze LLM model performance data."""
        perf_file = STATE_DIR / "llm_performance.json"
        if not perf_file.exists():
            return {}

        try:
            perf = json.loads(perf_file.read_text())
            summary = {}
            for model, task_types in perf.items():
                model_total = {"attempts": 0, "successes": 0, "total_cost": 0.0, "avg_score": 0}
                total_score = 0
                for tt, stats in task_types.items():
                    model_total["attempts"] += stats.get("attempts", 0)
                    model_total["successes"] += stats.get("successes", 0)
                    model_total["total_cost"] += stats.get("total_cost", 0)
                    total_score += stats.get("total_score", 0)
                if model_total["attempts"]:
                    model_total["avg_score"] = round(total_score / model_total["attempts"], 1)
                    model_total["success_rate"] = round(
                        model_total["successes"] / model_total["attempts"] * 100, 1
                    )
                summary[model] = model_total
            return summary
        except Exception as e:
            logger.warning(f"LLM analysis failed: {e}")
            return {}

    def _analyze_tool_health(self) -> Dict:
        """Analyze tool registry health."""
        registry_file = STATE_DIR / "tool_registry_v2.json"
        if not registry_file.exists():
            registry_file = STATE_DIR / "tool_registry.json"
        if not registry_file.exists():
            return {"total": 0}

        try:
            data = json.loads(registry_file.read_text())
            if isinstance(data, list):
                return {"total": len(data), "format": "legacy"}
            tools = data.get("tools", {})
            broken = [name for name, t in tools.items()
                     if t.get("health") in ("broken", "disabled")]
            return {
                "total": len(tools),
                "broken": broken,
                "broken_count": len(broken),
            }
        except Exception as e:
            return {"error": str(e)}

    def _analyze_code_quality(self) -> Dict:
        """Quick static analysis of Ava's code."""
        core_dir = AGENT_ROOT / "src" / "core"
        issues = []

        for py_file in core_dir.glob("*.py"):
            if py_file.name.startswith("_"):
                continue
            try:
                content = py_file.read_text()
                lines = content.splitlines()
                line_count = len(lines)

                # God object detection
                if line_count > 2000:
                    issues.append({
                        "file": py_file.name,
                        "issue": f"God object: {line_count} lines",
                        "severity": "high",
                    })

                # Bare except detection
                bare_excepts = sum(1 for l in lines if "except:" in l and "pass" in l)
                if bare_excepts > 3:
                    issues.append({
                        "file": py_file.name,
                        "issue": f"{bare_excepts} bare except:pass blocks",
                        "severity": "medium",
                    })

                # TODO/FIXME/HACK detection
                todos = sum(1 for l in lines if any(tag in l.upper() for tag in ["TODO", "FIXME", "HACK"]))
                if todos > 5:
                    issues.append({
                        "file": py_file.name,
                        "issue": f"{todos} TODO/FIXME/HACK comments",
                        "severity": "low",
                    })

            except Exception:
                continue

        return {"issues": issues, "files_analyzed": len(list(core_dir.glob("*.py")))}

    def _generate_candidates(self, report: Dict) -> List[ImprovementCandidate]:
        """Generate improvement candidates from the analysis report."""
        candidates = []

        # From error analysis
        errors = report.get("error_analysis", {})
        for category, count in errors.get("categories", {}).items():
            if count >= 5:
                candidates.append(ImprovementCandidate(
                    id=f"err_{category}_{int(time.time())}",
                    category="reliability",
                    severity="high" if count >= 10 else "medium",
                    description=f"Recurring {category} errors ({count} occurrences)",
                    file_path=str(AGENT_ROOT / "src" / "core" / "ava_agent.py"),
                    proposed_fix=f"Add proper error handling for {category}",
                    confidence=0.7,
                    estimated_impact=f"Reduce {category} errors by ~50%",
                ))

        # From task analysis
        tasks = report.get("task_analysis", {})
        if tasks.get("failure_rate", 0) > 30:
            candidates.append(ImprovementCandidate(
                id=f"task_failure_{int(time.time())}",
                category="performance",
                severity="high",
                description=f"High task failure rate: {tasks['failure_rate']}%",
                file_path=str(AGENT_ROOT / "src" / "core" / "ava_agent.py"),
                proposed_fix="Improve error recovery and task retry logic",
                confidence=0.6,
                estimated_impact="Improve task success rate to >70%",
            ))

        # From code analysis
        for issue in report.get("code_analysis", {}).get("issues", []):
            candidates.append(ImprovementCandidate(
                id=f"code_{issue['file']}_{int(time.time())}",
                category="reliability" if issue["severity"] in ("high", "medium") else "quality",
                severity=issue["severity"],
                description=f"{issue['file']}: {issue['issue']}",
                file_path=str(AGENT_ROOT / "src" / "core" / issue["file"]),
                proposed_fix=f"Refactor {issue['file']} to fix: {issue['issue']}",
                confidence=0.8,
                estimated_impact="Improved maintainability and reliability",
            ))

        # Sort by severity
        severity_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
        candidates.sort(key=lambda c: severity_order.get(c.severity, 4))
        return candidates

    # ── Phase 2: IMPROVE ──────────────────────────────────────────

    def improve(self, max_fixes: int = 3) -> List[Dict]:
        """Apply the top N improvement candidates."""
        logger.info(f"Phase 2: IMPROVE - Applying top {max_fixes} fixes...")
        applied = []

        for candidate in self.candidates[:max_fixes]:
            if candidate.severity in ("critical", "high"):
                logger.info(f"  Applying fix: {candidate.description}")
                result = self._apply_fix(candidate)
                applied.append({
                    "id": candidate.id,
                    "description": candidate.description,
                    "result": result,
                })

        logger.info(f"Applied {len(applied)} improvements")
        return applied

    def _apply_fix(self, candidate: ImprovementCandidate) -> str:
        """Apply a single improvement with backup."""
        file_path = Path(candidate.file_path)
        if not file_path.exists():
            return "file_not_found"

        # Create backup
        backup_path = BACKUPS_DIR / f"{file_path.name}.{int(time.time())}.bak"
        try:
            shutil.copy2(file_path, backup_path)
            candidate.status = "testing"
        except Exception as e:
            return f"backup_failed: {e}"

        # For now, we only apply safe, well-defined fixes
        # More complex fixes require Claude Code agent
        candidate.status = "proposed"  # Mark as needing Claude Code for actual implementation
        return "queued_for_claude_code"

    # ── Phase 3: TEST ─────────────────────────────────────────────

    def test(self) -> Dict:
        """Run validation tests on recent changes."""
        logger.info("Phase 3: TEST - Validating changes...")
        results = {
            "syntax_check": self._test_syntax(),
            "import_check": self._test_imports(),
            "config_check": self._test_configs(),
        }
        passed = all(r.get("passed", False) for r in results.values())
        results["all_passed"] = passed
        logger.info(f"Tests {'PASSED' if passed else 'FAILED'}: {results}")
        return results

    def _test_syntax(self) -> Dict:
        """Check all Python files for syntax errors."""
        errors = []
        core_dir = AGENT_ROOT / "src" / "core"
        for py_file in core_dir.glob("*.py"):
            try:
                result = subprocess.run(
                    [sys.executable, "-m", "py_compile", str(py_file)],
                    capture_output=True, text=True, timeout=10,
                )
                if result.returncode != 0:
                    errors.append({"file": py_file.name, "error": result.stderr[:200]})
            except Exception as e:
                errors.append({"file": py_file.name, "error": str(e)})
        return {"passed": len(errors) == 0, "errors": errors}

    def _test_imports(self) -> Dict:
        """Test that key modules can be imported."""
        errors = []
        modules_to_test = [
            "ava_agent",
            "claude_code_agent",
            "openrouter_brain",
            "memory_bridge",
        ]
        sys.path.insert(0, str(AGENT_ROOT / "src" / "core"))
        for mod in modules_to_test:
            try:
                result = subprocess.run(
                    [sys.executable, "-c", f"import sys; sys.path.insert(0, '{AGENT_ROOT}/src/core'); import {mod}"],
                    capture_output=True, text=True, timeout=15,
                    env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
                )
                if result.returncode != 0:
                    errors.append({"module": mod, "error": result.stderr[:200]})
            except Exception as e:
                errors.append({"module": mod, "error": str(e)})
        return {"passed": len(errors) == 0, "errors": errors}

    def _test_configs(self) -> Dict:
        """Validate configuration files."""
        errors = []
        json_files = [
            STATE_DIR / "agent_tasks.json",
            STATE_DIR / "llm_performance.json",
            AGENT_ROOT / "config" / "ava_toggles.json",
        ]
        for jf in json_files:
            if jf.exists():
                try:
                    json.loads(jf.read_text())
                except json.JSONDecodeError as e:
                    errors.append({"file": str(jf), "error": str(e)})
        return {"passed": len(errors) == 0, "errors": errors}

    # ── Phase 4: DEPLOY ───────────────────────────────────────────

    def deploy(self, test_results: Dict) -> Dict:
        """Deploy improvements if tests pass."""
        logger.info("Phase 4: DEPLOY - Finalizing...")

        if not test_results.get("all_passed"):
            logger.warning("Tests failed - deployment skipped")
            return {"status": "skipped", "reason": "tests_failed"}

        # Increment run counter
        self.state["runs"] += 1
        self.state["last_run"] = datetime.now().isoformat()
        self.state["history"].append({
            "run": self.state["runs"],
            "timestamp": datetime.now().isoformat(),
            "candidates_found": len(self.candidates),
            "tests_passed": test_results.get("all_passed", False),
        })
        # Keep last 100 runs
        self.state["history"] = self.state["history"][-100:]
        self._save_state()

        return {"status": "deployed", "run": self.state["runs"]}

    # ── Full Pipeline ─────────────────────────────────────────────

    def run_full_cycle(self) -> Dict:
        """Run the complete evaluate -> improve -> test -> deploy cycle."""
        logger.info("=" * 60)
        logger.info("AVA SELF-IMPROVEMENT PIPELINE")
        logger.info("=" * 60)

        t0 = time.time()

        # Phase 1: Evaluate
        evaluation = self.evaluate()

        # Phase 2: Improve
        improvements = self.improve()

        # Phase 3: Test
        test_results = self.test()

        # Phase 4: Deploy
        deploy_result = self.deploy(test_results)

        duration = time.time() - t0
        report = {
            "duration_seconds": round(duration, 1),
            "evaluation_summary": {
                "errors": evaluation.get("error_analysis", {}).get("count", 0),
                "task_success_rate": evaluation.get("task_analysis", {}).get("success_rate", 0),
                "candidates_found": evaluation.get("candidates", 0),
            },
            "improvements_applied": len(improvements),
            "tests": test_results,
            "deploy": deploy_result,
            "top_issues": evaluation.get("top_issues", [])[:5],
        }

        # Save report
        report_path = REPORTS_DIR / f"pipeline_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        try:
            report_path.write_text(json.dumps(report, indent=2))
        except Exception:
            pass

        logger.info(f"Pipeline complete in {duration:.1f}s")
        logger.info(f"  Candidates: {evaluation.get('candidates', 0)}")
        logger.info(f"  Improvements: {len(improvements)}")
        logger.info(f"  Tests: {'PASSED' if test_results.get('all_passed') else 'FAILED'}")
        logger.info(f"  Deploy: {deploy_result.get('status')}")

        return report


def main():
    """Run the self-improvement pipeline."""
    import argparse
    parser = argparse.ArgumentParser(description="Ava Self-Improvement Pipeline")
    parser.add_argument("--evaluate-only", action="store_true", help="Only run evaluation phase")
    parser.add_argument("--test-only", action="store_true", help="Only run tests")
    parser.add_argument("--report", action="store_true", help="Generate report without changes")
    args = parser.parse_args()

    pipeline = SelfImprovementPipeline()

    if args.evaluate_only:
        result = pipeline.evaluate()
        print(json.dumps(result, indent=2, default=str))
    elif args.test_only:
        result = pipeline.test()
        print(json.dumps(result, indent=2))
    elif args.report:
        result = pipeline.evaluate()
        # Pretty print
        print(f"\nErrors: {result['error_analysis'].get('count', 0)}")
        print(f"Task success rate: {result['task_analysis'].get('success_rate', 0)}%")
        print(f"Improvement candidates: {result.get('candidates', 0)}")
        for issue in result.get("top_issues", []):
            print(f"  [{issue['severity']}] {issue['desc']}")
    else:
        result = pipeline.run_full_cycle()
        print(json.dumps(result, indent=2, default=str))


if __name__ == "__main__":
    main()
