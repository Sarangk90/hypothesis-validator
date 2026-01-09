"""
Example: Validating an AI-Powered Recipe Meal Planner hypothesis

Run with: python examples/example_hypothesis.py
"""

import asyncio

# This will work after the project is built
# from hypothesis_validator import HypothesisValidator

EXAMPLE_HYPOTHESIS = '''
Product: "AI-Powered Recipe Meal Planner"

A mobile app that generates personalized weekly meal plans based on dietary
preferences, ingredient availability, and nutritional goals.

Target Personas:
- Busy professionals (25-45) who want healthy meals
- Parents managing family nutrition
- Fitness enthusiasts tracking macros
- People with dietary restrictions (vegan, gluten-free, etc.)

Core Problem:
People struggle to maintain healthy eating habits due to lack of time for meal
planning, limited recipe ideas, and difficulty balancing nutrition with taste
preferences.

First Wedge: Targeting fitness enthusiasts who already track macros but need
meal planning automation.
'''


async def main():
    # Import here to avoid issues before project is built
    from hypothesis_validator import HypothesisValidator

    print("=" * 80)
    print("HYPOTHESIS VALIDATOR")
    print("Testing: AI-Powered Recipe Meal Planner")
    print("=" * 80)

    validator = HypothesisValidator(
        hypothesis=EXAMPLE_HYPOTHESIS,
        max_iterations=3,
        confidence_threshold=0.7
    )

    report, state = await validator.run()

    # Print report
    print("\n" + "=" * 80)
    print("VALIDATION REPORT")
    print("=" * 80)
    print(report)

    # Print summary
    print("\n" + "=" * 80)
    print("SUMMARY")
    print("=" * 80)
    print(f"Verdict: {state.verdict.value.upper() if state.verdict else 'N/A'}")
    print(f"Weighted Score: {state.weighted_score():.2f}/10")
    print(f"Evidence Collected: {len(state.evidence)}")
    print(f"Iterations Completed: {state.iteration}")
    print(f"Unresolved Gaps: {len(state.unresolved_gaps())}")

    # Save outputs
    from pathlib import Path
    from datetime import datetime

    outputs_dir = Path("outputs")
    outputs_dir.mkdir(exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    # Save report
    report_path = outputs_dir / f"meal_planner_report_{timestamp}.md"
    report_path.write_text(report)
    print(f"\nReport saved: {report_path}")

    # Save state as JSON
    state_path = outputs_dir / f"meal_planner_state_{timestamp}.json"
    state_path.write_text(state.model_dump_json(indent=2))
    print(f"State saved: {state_path}")


if __name__ == "__main__":
    asyncio.run(main())
