"""System test with the real model: 20 inputs for NFR-1, NFR-2 and NFR-5 (test plan T-N1,
T-N2, T-N5), and the recipes themselves for the quality check of DECIDE-15.

It talks to the running app exactly like the page does: one POST /api/ai-ideas, then three
POST /api/generate-ai at the same time, each with a 100 s limit (AI_TIMEOUT_MS in script.js).

The checks below do NOT use the app's own matching code. That code is what is being tested,
so it cannot also be the oracle (Lecture 6). The checks are deliberately simple and strict:
whatever they cannot decide for sure is listed under "check by hand" in the results file.

Run it (Ollama running with the model, app started in another terminal):
    cd backend
    uv run uvicorn app.main:app --env-file ../.env        # terminal 1
    uv run python systemtest/run_20_inputs.py             # terminal 2, about 10 to 30 minutes
    uv run python systemtest/run_20_inputs.py --only 3    # quick try with the first 3 inputs
    uv run python systemtest/run_20_inputs.py --pick 4,7  # only inputs 4 and 7 again
The results are written to docs/system_tests/.
"""

import argparse
import asyncio
import datetime
import pathlib
import re
import time

import httpx

ALL_BASICS = ["oil", "salt", "sugar", "pepper", "flour", "butter", "vinegar", "water", "spices"]
LIMIT_S = 60  # NFR-5 after DECIDE-4: 60 seconds in at least 95 % of requests
REQUEST_TIMEOUT_S = 100  # the page gives up after 100 s (AI_TIMEOUT_MS)


def g(name, quantity, unit, flagged=False):
    return {"name": name, "quantity": quantity, "unit": unit, "flagged": flagged}


# 20 inputs: 1 to 3 groceries flagged each (T-N2), different kitchens, and some traps where a
# compound name could be mistaken for a grocery (stock, paste, coconut milk, sweet potatoes).
INPUTS = [
    ([g("eggs", 6, "piece"), g("rice", 500, "g"), g("spinach", 200, "g", True)],
     ALL_BASICS, ["stove", "pan", "pot", "oven"], 1),
    ([g("chicken", 400, "g", True), g("rice", 300, "g"), g("onion", 2, "piece")],
     ALL_BASICS, ["stove", "pan", "pot"], 1),
    ([g("pasta", 500, "g"), g("tomatoes", 4, "piece", True), g("garlic", 3, "piece")],
     ALL_BASICS, ["stove", "pan", "pot"], 1),
    ([g("potatoes", 1, "kg"), g("eggs", 4, "piece", True), g("cheese", 200, "g", True)],
     ALL_BASICS, ["stove", "oven"], 1),
    ([g("milk", 1, "l", True), g("oats", 500, "g"), g("bananas", 3, "piece")],
     ["sugar", "water"], ["microwave"], 1),
    ([g("ground beef", 500, "g", True), g("tomatoes", 3, "piece"), g("onion", 1, "piece"),
      g("pasta", 400, "g")], ALL_BASICS, ["stove", "pan", "pot"], 2),
    ([g("salmon", 300, "g", True), g("lemon", 1, "piece"), g("rice", 300, "g")],
     ALL_BASICS, ["stove", "pot", "oven"], 1),
    ([g("tofu", 400, "g", True), g("broccoli", 300, "g", True), g("rice", 400, "g"),
      g("soy sauce", 100, "ml")], ["oil", "salt"], ["stove", "pan", "pot"], 1),
    ([g("carrots", 500, "g", True), g("lentils", 250, "g"), g("onion", 2, "piece")],
     ALL_BASICS, ["stove", "pot"], 1),
    ([g("bread", 6, "piece"), g("eggs", 4, "piece"), g("cheese", 150, "g", True),
      g("ham", 200, "g")], ALL_BASICS, ["stove", "pan"], 2),
    ([g("zucchini", 2, "piece", True), g("bell pepper", 2, "piece", True), g("feta", 200, "g"),
      g("couscous", 300, "g")], ALL_BASICS, ["stove", "pot", "oven"], 1),
    ([g("chickpeas", 400, "g"), g("coconut milk", 400, "ml", True), g("spinach", 200, "g"),
      g("rice", 300, "g")], ALL_BASICS, ["stove", "pot"], 2),
    ([g("apples", 4, "piece", True), g("eggs", 3, "piece")], ALL_BASICS, ["oven", "stove"], 1),
    ([g("mushrooms", 300, "g", True), g("cream", 200, "ml", True), g("pasta", 400, "g")],
     ALL_BASICS, ["stove", "pan", "pot"], 1),
    ([g("sweet potatoes", 2, "piece", True), g("black beans", 400, "g"),
      g("tortillas", 6, "piece")], ALL_BASICS, ["stove", "pan", "oven"], 1),
    ([g("cabbage", 1, "piece", True), g("sausages", 4, "piece", True), g("potatoes", 500, "g")],
     ALL_BASICS, ["stove", "pot", "pan"], 3),
    ([g("yogurt", 500, "g", True), g("cucumber", 1, "piece"), g("garlic", 2, "piece"),
      g("flatbread", 4, "piece")], ALL_BASICS, [], 1),
    ([g("shrimp", 300, "g", True), g("noodles", 250, "g"), g("garlic", 3, "piece"),
      g("ginger", 50, "g")], ["oil", "salt", "pepper"], ["stove", "pan"], 1),
    ([g("eggs", 10, "piece", True), g("milk", 500, "ml")], ["salt", "oil"], ["stove", "pan"], 1),
    ([g("pumpkin", 1, "kg", True), g("onion", 1, "piece"), g("cream", 200, "ml")],
     ALL_BASICS, ["stove", "pot", "blender"], 4),
]  # fmt: skip

# Words in the steps that show an appliance is used (only used to list cases for a check
# by hand, since a step can also say "no oven needed").
APPLIANCE_WORDS = {
    "oven": ["oven", "bake", "roast"],
    "microwave": ["microwave"],
    "blender": ["blender", "blend", "puree", "purée"],
    "pan": ["pan", "skillet", "wok", "fry"],
    "pot": ["pot", "saucepan", "boil", "simmer"],
    "stove": ["stove", "heat", "boil", "simmer", "fry", "sauté", "saute"],
}
BASIC_WORDS = {
    "oil": ["oil"], "salt": ["salt"], "sugar": ["sugar"], "pepper": ["pepper"],
    "flour": ["flour"], "butter": ["butter"], "vinegar": ["vinegar"], "water": ["water"],
}  # fmt: skip


def words(text):
    """Lower-case words without plural endings: "Tomatoes" -> "tomato"."""
    out = []
    for word in re.findall(r"[a-zäöüé]+", text.lower()):
        if word.endswith("ies"):
            word = word[:-3] + "y"
        elif word.endswith("oes"):
            word = word[:-2]
        elif word.endswith("s") and not word.endswith("ss"):
            word = word[:-1]
        out.append(word)
    return out


def grocery_of(ingredient, groceries):
    """The grocery an ingredient is made of: all words of the grocery name appear in it."""
    found = [gr["name"] for gr in groceries if set(words(gr["name"])) <= set(words(ingredient))]
    return max(found, key=len) if found else None


def check(recipe, groceries, basics, appliances):
    """Returns (violations, to_check_by_hand) for one recipe shown to the user."""
    violations, by_hand = [], []
    used = set()
    for ing in recipe["ingredients"]:
        name = ing["name"]
        grocery = grocery_of(name, groceries)
        if grocery:
            used.add(grocery)
            if set(words(name)) - set(words(grocery)):
                by_hand.append(f"'{name}' counted as the user's '{grocery}': same food?")
            continue
        mentioned = [b for b, ws in BASIC_WORDS.items() if any(w in words(name) for w in ws)]
        if mentioned and not set(mentioned) & set(basics):
            violations.append(f"NFR-1: '{name}' needs the basic {mentioned[0]}, not selected")
        elif mentioned:
            continue  # a selected basic like salt or oil
        elif ing.get("pantry") and "spices" in basics:
            by_hand.append(f"'{name}' treated as dried herbs & spices: is it one?")
        else:
            violations.append(f"NFR-1: '{name}' is neither an entered grocery nor a basic")
    for appliance in recipe.get("appliances", []):
        if appliance not in appliances:
            violations.append(f"NFR-1: needs the {appliance}, which is not selected")
    steps = " ".join(recipe.get("steps", [])).lower()
    for appliance, hints in APPLIANCE_WORDS.items():
        if appliance not in appliances and any(re.search(rf"\b{h}", steps) for h in hints):
            by_hand.append(f"steps mention the {appliance} ({'/'.join(hints)}), not selected")
    flagged = [gr["name"] for gr in groceries if gr["flagged"]]
    if flagged and not used & set(flagged):
        violations.append(f"NFR-2: uses none of the flagged {', '.join(flagged)}")
    return violations, by_hand


async def one_input(client, groceries, basics, appliances, servings):
    """Like findAIRecipes() in script.js: plan three dishes, then write them in parallel."""
    request = {"groceries": groceries, "basics": basics, "appliances": appliances,
               "servings": servings}  # fmt: skip
    start = time.monotonic()
    first = None
    plan = (await client.post("/api/ai-ideas", json=request)).json()
    ideas = plan.get("ideas") or []
    if plan.get("message") and not ideas:
        return {"seconds": time.monotonic() - start, "first": None, "recipes": [],
                "messages": [plan["message"]], "ideas": []}  # fmt: skip

    async def write(slot):
        nonlocal first
        body = dict(request, slot=slot, **({"dish": ideas[slot]} if slot < len(ideas) else {}))
        try:
            data = (await client.post("/api/generate-ai", json=body)).json()
        except httpx.TimeoutException:
            return None, f"slot {slot}: no answer within {REQUEST_TIMEOUT_S} s (page gives up)"
        if data.get("recipes"):
            first = first or time.monotonic() - start
            return data["recipes"][0], None
        return None, data.get("message")

    results = await asyncio.gather(*(write(slot) for slot in range(3)))
    recipes, seen = [], set()
    for recipe, _ in results:
        if recipe and recipe["title"].strip().lower() not in seen:  # the page shows it once
            seen.add(recipe["title"].strip().lower())
            recipes.append(recipe)
    messages = [m for _, m in results if m]
    return {"seconds": time.monotonic() - start, "first": first, "recipes": recipes,
            "messages": messages, "ideas": ideas}  # fmt: skip


def grocery_text(gr):
    return f"{gr['quantity']:g} {gr['unit']} {gr['name']}" + (" (flagged)" if gr["flagged"] else "")


def amount(ing):
    return f"{ing['amount']:g} {ing['unit']} {ing['name']}" + (" (basic)" if ing.get("pantry") else "")


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--only", type=int, default=len(INPUTS), help="run only the first N")
    parser.add_argument("--pick", help="run only these inputs, e.g. --pick 4,7,11")
    args = parser.parse_args()
    inputs = INPUTS[: args.only]
    if args.pick:
        inputs = [INPUTS[int(n) - 1] for n in args.pick.split(",")]

    timeout = httpx.Timeout(REQUEST_TIMEOUT_S)
    async with httpx.AsyncClient(base_url=args.url, timeout=timeout) as client:
        model = "unknown"
        try:
            await client.post("/api/ai-warmup")  # the page does this when it opens
            loaded = (await client.get("http://localhost:11434/api/ps")).json()["models"]
            model = ", ".join(m["name"] for m in loaded) or model  # the model Ollama has loaded
        except (httpx.HTTPError, ValueError, KeyError):
            pass
        runs = []
        for n, (groceries, basics, appliances, servings) in enumerate(inputs, 1):
            print(f"Input {n}/{len(inputs)}: {', '.join(gr['name'] for gr in groceries)} ...")
            try:
                run = await one_input(client, groceries, basics, appliances, servings)
            except httpx.HTTPError as error:
                run = {"seconds": float("nan"), "first": None, "recipes": [], "ideas": [],
                       "messages": [f"request failed: {type(error).__name__}"]}  # fmt: skip
            run["checks"] = [check(r, groceries, basics, appliances) for r in run["recipes"]]
            runs.append((groceries, basics, appliances, servings, run))
            print(f"   {len(run['recipes'])} recipe(s) in {run['seconds']:.0f} s")

    write_results(runs, model)


def write_results(runs, model):
    now = datetime.datetime.now()
    over = sum(1 for *_, r in runs if not r["seconds"] <= LIMIT_S)
    allowed = len(runs) // 20 or 0  # 95 %: at most 1 of 20
    shown = sum(len(r["recipes"]) for *_, r in runs)
    nfr1 = sum(1 for *_, r in runs for v, _ in r["checks"] if any(x.startswith("NFR-1") for x in v))
    nfr2 = sum(1 for *_, r in runs for v, _ in r["checks"] if any(x.startswith("NFR-2") for x in v))
    hand = sum(len(h) for *_, r in runs for _, h in r["checks"])
    lines = [
        f"# System test: {len(runs)} inputs with the real model ({now:%d %b %Y, %H:%M})",
        "",
        f"Model: {model}. Made by backend/systemtest/run_20_inputs.py (test plan T-N1, T-N2, T-N5).",
        "",
        "| Requirement | Target | Result | Verdict |",
        "|---|---|---|---|",
        (f"| NFR-1 Correctness | 0 recipes with an ingredient or appliance outside the input "
         f"| {nfr1} of {shown} recipes | {'pass' if nfr1 == 0 else 'FAIL'} (after the check by hand) |"),
        (f"| NFR-2 Completeness | 0 recipes without a flagged grocery | {nfr2} of {shown} recipes "
         f"| {'pass' if nfr2 == 0 else 'FAIL'} |"),
        (f"| NFR-5 Response time | at most {allowed} of {len(runs)} inputs over {LIMIT_S} s "
         f"| {over} of {len(runs)} over {LIMIT_S} s | {'pass' if over <= allowed else 'FAIL'} |"),
        "",
        f"Recipes shown: {shown} of {3 * len(runs)} possible. Cases to check by hand: {hand}.",
        "",
        "| # | Groceries (* = flagged) | Recipes | First recipe | All done | Violations |",
        "|---|---|---|---|---|---|",
    ]
    for n, (groceries, *_rest, run) in enumerate(runs, 1):
        names = ", ".join(gr["name"] + ("*" if gr["flagged"] else "") for gr in groceries)
        first = f"{run['first']:.0f} s" if run["first"] else "-"
        bad = sum(len(v) for v, _ in run["checks"])
        lines.append(f"| {n} | {names} | {len(run['recipes'])} | {first} | {run['seconds']:.0f} s | {bad} |")
    lines += ["", "## Every input in detail (also for the quality check, DECIDE-15)", ""]
    for n, (groceries, basics, appliances, servings, run) in enumerate(runs, 1):
        lines += [
            f"### Input {n}",
            "",
            f"- Groceries: {', '.join(grocery_text(gr) for gr in groceries)}",
            f"- Basics: {', '.join(basics) or 'none'}; appliances: {', '.join(appliances) or 'none'}; servings: {servings}",
            f"- Planned dishes: {', '.join(run['ideas']) or '-'}",
            f"- Time: first recipe {run['first'] or 0:.0f} s, all done {run['seconds']:.0f} s",
        ]
        if run["messages"]:
            lines.append(f"- Messages: {' | '.join(run['messages'])}")
        for recipe, (violations, by_hand) in zip(run["recipes"], run["checks"], strict=True):
            used = ", ".join(recipe.get("appliances", [])) or "none"
            lines += ["", f"**{recipe['title']}** ({recipe['servings']} serving(s), {used})", ""]
            lines += [f"- {amount(i)}" for i in recipe["ingredients"]]
            lines += [f"{k}. {s}" for k, s in enumerate(recipe["steps"], 1)]
            lines += [f"- VIOLATION {v}" for v in violations]
            lines += [f"- CHECK BY HAND: {h}" for h in by_hand]
            lines += ["- Quality (fill in): title fits? amounts realistic? cooking mistakes?"]
        lines.append("")
    folder = pathlib.Path(__file__).resolve().parents[2] / "docs" / "system_tests"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"nfr_run_{now:%Y-%m-%d_%H%M}.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    print(f"\nNFR-1: {nfr1} violation(s), NFR-2: {nfr2}, NFR-5: {over} of {len(runs)} over {LIMIT_S} s")
    print(f"Results: {path}")


if __name__ == "__main__":
    asyncio.run(main())
