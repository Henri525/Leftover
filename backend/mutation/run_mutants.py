"""Mutation testing on Leftover's key rules (Lecture 6, "Mutation Analysis").

Each mutant changes one rule in the app. All tests run after each change.
A mutant is "killed" when at least one test that passed before now fails.
Run from backend/:  uv run python mutation/run_mutants.py  (takes about a minute)
"""

import pathlib
import re
import subprocess

MUTANTS = [
    # (id, requirement, file, original text, mutated text, what the bug means)
    ("M-1", "FR-11", "app/services/ai_recipe.py", "        if result.extras:", "        if False:",
     "ingredient check switched off: recipes with ingredients the user lacks are kept"),
    ("M-2", "FR-11", "app/services/ai_recipe.py", "MIN_USED = 2", "MIN_USED = 1",
     "a recipe may use just 1 of the user's groceries instead of 2"),
    ("M-3", "FR-13", "app/services/ai_recipe.py", "        if missing_flagged:", "        if False:",
     "flagged check switched off: recipes ignoring 'use first' groceries are kept"),
    ("M-4", "diet", "app/services/ai_recipe.py", "carbs > 20", "carbs > 200",
     "keto limit raised from 20 g to 200 g carbs"),
    ("M-5", "diet", "app/services/ai_recipe.py", "carbs > 35", "carbs > 350",
     "low-carb limit raised from 35 g to 350 g carbs"),
    ("M-6", "calories", "app/services/ai_recipe.py", "request.max_calories * 1.1", "request.max_calories * 2",
     "calorie limit may be exceeded by 100% instead of 10%"),
    ("M-7", "quick", "app/services/ai_recipe.py", "minutes > QUICK_MINUTES", "minutes > QUICK_MINUTES + 30",
     "'under 30 min' lets 60-minute recipes through"),
    ("M-8", "FR-15/16", "app/services/ai_recipe.py", 'if not answer.get("steps") or not names:', "if False:",
     "recipes without ingredients or steps are kept"),
    ("M-9", "repeat", "app/services/ai_recipe.py", "if any(same_name(title, old)", "if False and any(same_name(title, old)",
     "'try 3 other recipes' may return the same dish again"),
    ("M-10", "FR-30", "app/models.py", "if self.mode == Mode.ingredients and not self.groceries:", "if False:",
     "generate allowed with no groceries"),
    ("M-11", "FR-32", "app/models.py", "quantity: float | None = Field(default=None, gt=0)",
     "quantity: float | None = Field(default=None, ge=0)", "quantity 0 accepted"),
    ("M-12", "FR-43", "app/models.py", "servings: int = Field(default=2, ge=1, le=20)",
     "servings: int = Field(default=2, ge=0, le=20)", "0 servings accepted"),
    ("M-13", "FR-29", "app/services/pantry.py", "    if core in BASICS:\n        return True",
     "    if core in BASICS:\n        return False", "basics like salt are treated as missing groceries"),
    ("M-14", "FR-34", "app/services/ai_recipe.py", '"timeout": "The local AI took too long. Try again, or use a smaller model."',
     '"timeout": "The local AI took far too long to answer your request this time, so please wait a moment, check that Ollama is running and then try again."',
     "timeout notice longer than 20 words (NFR-4)"),
    ("M-15", "FR-34", "app/services/ai_recipe.py", "    if response.status_code == 404:", "    if False:",
     "'model not downloaded' is reported as 'Ollama not running'"),
]


def failing_tests():
    run = subprocess.run(
        ["uv", "run", "pytest", "-q", "--tb=no", "-p", "no:cacheprovider", "-rf"],
        check=False, capture_output=True, text=True,
    )
    return set(re.findall(r"^FAILED (\S+)", run.stdout, re.MULTILINE))


def main():
    baseline = failing_tests()
    print(f"Baseline: {len(baseline)} tests fail on purpose (known defects D-1 to D-5)\n")
    killed = 0
    for mid, req, path, old, new, meaning in MUTANTS:
        file = pathlib.Path(path)
        original = file.read_text()
        assert original.count(old) == 1, f"{mid}: text not found exactly once"
        file.write_text(original.replace(old, new))
        try:
            newly_failing = failing_tests() - baseline
        finally:
            file.write_text(original)
        verdict = "KILLED" if newly_failing else "SURVIVED"
        killed += bool(newly_failing)
        catchers = ", ".join(sorted(t.split("::")[-1] for t in newly_failing)[:3])
        print(f"{mid} [{req}] {verdict}: {meaning}")
        if newly_failing:
            print(f"      caught by {len(newly_failing)} test(s), e.g. {catchers}")
    print(f"\nMutation score: {killed} of {len(MUTANTS)} killed = {killed / len(MUTANTS):.0%}")


if __name__ == "__main__":
    main()
