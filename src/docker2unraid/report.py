"""Plan and adoption report output."""

from __future__ import annotations

import json
from typing import TextIO

from docker2unraid.adopt import Result
from docker2unraid.reconcile import Action, Plan


def print_plan(stream: TextIO, plan: Plan) -> None:
    print(f"Host: {plan.host}\n", file=stream)
    for s in plan.services:
        line = f"{s.action.value:<8} {s.compose_service:<16}"
        if s.match_name:
            line += f" → {s.match_name}"
        if s.reason:
            line += f" ({s.reason})"
        print(line, file=stream)
        for warn in s.warnings:
            print(f"         ! {warn}", file=stream)


def print_plan_json(stream: TextIO, plan: Plan) -> None:
    payload = {
        "host": plan.host,
        "services": [
            {
                "compose_service": s.compose_service,
                "action": s.action.value,
                "match_name": s.match_name,
                "match_image": s.match_image,
                "reason": s.reason,
                "warnings": s.warnings,
            }
            for s in plan.services
        ],
    }
    json.dump(payload, stream, indent=2)
    print(file=stream)


def print_checklist(stream: TextIO, plan: Plan) -> None:
    print("\nManual Apply checklist (v1):", file=stream)
    print("  1. Review plan output and back up appdata for REPLACE services", file=stream)
    print("  2. Copy generated XML to /boot/config/plugins/dockerMan/templates-user/ on Unraid", file=stream)
    print("  3. Docker tab → stop REPLACE containers (leave SKIP services running)", file=stream)
    print("  4. Edit each container → Apply (or Add Container from template)", file=stream)
    print("  5. Verify health and logs", file=stream)
    replace = [s.match_name for s in plan.services if s.action == Action.REPLACE and s.match_name]
    if replace:
        print(f"  Stop before Apply: {', '.join(replace)}", file=stream)


def print_adoption(stream: TextIO, results: list[Result]) -> None:
    for r in results:
        print(f"\n=== {r.service} ===", file=stream)
        for line in r.adopted:
            print(f"  ADOPT  {line}", file=stream)
        for line in r.updated:
            print(f"  UPDATE {line}", file=stream)
        for line in r.added:
            print(f"  ADD    {line}", file=stream)
        for line in r.warnings:
            print(f"  WARN   {line}", file=stream)
