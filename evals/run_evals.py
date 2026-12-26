"""
Eval runner for the smart assistant.

Runs routing, tool-selection, and end-to-end evaluations against the live
agent pipeline and prints a scorecard.

Usage:
    python -m evals.run_evals                  # run all
    python -m evals.run_evals --category routing
    python -m evals.run_evals --category tools
    python -m evals.run_evals --category e2e
"""

import argparse
import asyncio
import sys
import time
from dataclasses import dataclass, field

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai.types import Content, Part

from smart_assistant.agent import root_agent
from evals.cases import ROUTING_CASES, TOOL_SELECTION_CASES, END_TO_END_CASES


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

@dataclass
class EvalResult:
    case_input: str
    passed: bool
    expected: str = ""
    actual: str = ""
    detail: str = ""


@dataclass
class Scorecard:
    category: str
    results: list[EvalResult] = field(default_factory=list)

    @property
    def total(self) -> int:
        return len(self.results)

    @property
    def passed(self) -> int:
        return sum(1 for r in self.results if r.passed)

    @property
    def accuracy(self) -> float:
        return (self.passed / self.total * 100) if self.total else 0.0


async def _run_agent(message: str, user_id: str = "eval_user") -> dict:
    """Send a message through the full agent pipeline, return structured info."""
    session_service = InMemorySessionService()
    session = await session_service.create_session(
        app_name=root_agent.name,
        user_id=user_id,
    )
    runner = Runner(
        agent=root_agent,
        session_service=session_service,
        app_name=root_agent.name,
    )

    final_text = ""
    agents_invoked = []
    tools_called = []

    max_retries = 3
    for attempt in range(max_retries):
        try:
            async for event in runner.run_async(
                user_id=user_id,
                session_id=session.id,
                new_message=Content(role="user", parts=[Part(text=message)]),
            ):
                if hasattr(event, "author") and event.author:
                    agents_invoked.append(event.author)

                if hasattr(event, "actions") and event.actions:
                    if hasattr(event.actions, "escalate") and event.actions.escalate:
                        pass
                    if hasattr(event, "get_function_calls"):
                        for fc in (event.get_function_calls() or []):
                            tools_called.append(fc.name)

                if event.is_final_response():
                    try:
                        final_text = event.content.parts[0].text
                    except (AttributeError, IndexError):
                        final_text = ""
            break
        except Exception as e:
            if "429" in str(e) or "RESOURCE_EXHAUSTED" in str(e):
                wait = 5 * (attempt + 1)
                print(f"    Rate limited, waiting {wait}s before retry...")
                await asyncio.sleep(wait)
                agents_invoked.clear()
                tools_called.clear()
            else:
                raise

    return {
        "text": final_text,
        "agents": agents_invoked,
        "tools": tools_called,
    }


DELAY_BETWEEN_CALLS = 5


# ---------------------------------------------------------------------------
# Eval runners
# ---------------------------------------------------------------------------

async def eval_routing() -> Scorecard:
    """Test that the router delegates to the correct sub-agent."""
    card = Scorecard(category="Routing")

    for i, case in enumerate(ROUTING_CASES):
        if i > 0:
            await asyncio.sleep(DELAY_BETWEEN_CALLS)
        result = await _run_agent(case["input"])
        expected = case["expected_agent"]
        agents = result["agents"]

        passed = expected in agents
        card.results.append(EvalResult(
            case_input=case["input"],
            passed=passed,
            expected=expected,
            actual=", ".join(agents) if agents else "(none)",
        ))
        print(f"  [{'PASS' if passed else 'FAIL'}] {case['input']}")

    return card


async def eval_tool_selection() -> Scorecard:
    """Test that the planner calls the correct tool."""
    card = Scorecard(category="Tool Selection")

    for i, case in enumerate(TOOL_SELECTION_CASES):
        if i > 0:
            await asyncio.sleep(DELAY_BETWEEN_CALLS)
        result = await _run_agent(case["input"])
        expected = case["expected_tool"]
        tools = result["tools"]

        passed = expected in tools
        card.results.append(EvalResult(
            case_input=case["input"],
            passed=passed,
            expected=expected,
            actual=", ".join(tools) if tools else "(none)",
        ))
        print(f"  [{'PASS' if passed else 'FAIL'}] {case['input']}")

    return card


async def eval_end_to_end() -> Scorecard:
    """Test full pipeline responses against assertion lambdas."""
    card = Scorecard(category="End-to-End")

    for i, case in enumerate(END_TO_END_CASES):
        if i > 0:
            await asyncio.sleep(DELAY_BETWEEN_CALLS)
        result = await _run_agent(case["input"])
        response_text = result["text"]

        all_passed = all(fn(response_text) for fn in case["assertions"])
        card.results.append(EvalResult(
            case_input=case["input"],
            passed=all_passed,
            expected=case.get("description", ""),
            actual=response_text[:120] + ("..." if len(response_text) > 120 else ""),
        ))
        print(f"  [{'PASS' if all_passed else 'FAIL'}] {case['input']}")

    return card


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

def print_scorecard(card: Scorecard) -> None:
    print(f"\n{'='*70}")
    print(f" {card.category} Evals — {card.passed}/{card.total} passed ({card.accuracy:.1f}%)")
    print(f"{'='*70}")

    for r in card.results:
        icon = "PASS" if r.passed else "FAIL"
        print(f"  [{icon}] \"{r.case_input}\"")
        if not r.passed:
            print(f"         expected: {r.expected}")
            print(f"         actual:   {r.actual}")

    print()


def print_summary(cards: list[Scorecard], elapsed: float) -> None:
    print(f"\n{'#'*70}")
    print(f" EVAL SUMMARY  ({elapsed:.1f}s)")
    print(f"{'#'*70}")
    total = sum(c.total for c in cards)
    passed = sum(c.passed for c in cards)
    for c in cards:
        status = "PASS" if c.passed == c.total else "MIXED"
        print(f"  [{status}] {c.category:20s}  {c.passed}/{c.total}  ({c.accuracy:.1f}%)")
    print(f"  {'─'*50}")
    overall = (passed / total * 100) if total else 0
    print(f"  {'TOTAL':25s}  {passed}/{total}  ({overall:.1f}%)")
    print()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

async def main():
    parser = argparse.ArgumentParser(description="Run smart assistant evals")
    parser.add_argument(
        "--category",
        choices=["routing", "tools", "e2e", "all"],
        default="all",
        help="Which eval category to run",
    )
    args = parser.parse_args()

    start = time.time()
    cards: list[Scorecard] = []

    if args.category in ("routing", "all"):
        print("\nRunning routing evals...")
        cards.append(await eval_routing())

    if args.category in ("tools", "all"):
        print("Running tool selection evals...")
        cards.append(await eval_tool_selection())

    if args.category in ("e2e", "all"):
        print("Running end-to-end evals...")
        cards.append(await eval_end_to_end())

    elapsed = time.time() - start

    for c in cards:
        print_scorecard(c)

    print_summary(cards, elapsed)

    total_passed = sum(c.passed for c in cards)
    total_cases = sum(c.total for c in cards)
    sys.exit(0 if total_passed == total_cases else 1)


if __name__ == "__main__":
    asyncio.run(main())
