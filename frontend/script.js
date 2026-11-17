// Leftover: the page keeps the ingredient list, asks the server for recipes
// (POST /api/generate, or /api/generate-ai for the local AI) and shows at most three of them.

const MAX_RECIPES = 3;
const MAX_SERVINGS = 6;
const REQUEST_TIMEOUT_MS = 30000;
const AI_TIMEOUT_MS = 200000; // a local model can need a minute or more
const IMAGE_TIMEOUT_MS = 320000; // the picture comes after the recipe and can take longer
const SOURCES = ["spoonacular", "ai"];
const MODES = ["ingredients", "describe"];
const STYLES = ["easy", "gourmet"];
const DIETS = ["vegan", "vegetarian", "gluten-free", "dairy-free", "keto", "low-carb"];
const MIN_BRIEF = 8;
const VISIT_KEY = "leftover.visit";
const SUGGESTIONS = [
  "eggs", "spinach", "rice", "tomatoes", "cheese", "chicken",
  "potatoes", "pasta", "onion", "milk", "mushrooms", "carrots"
];
const SUGGESTIONS_SHOWN = 6;

const form = document.querySelector("#ingredient-form");
const input = document.querySelector("#ingredient-input");
const suggestionList = document.querySelector("#suggestion-list");
const chipList = document.querySelector("#ingredient-list");
const emptyState = document.querySelector("#empty-state");
const flagHint = document.querySelector("#flag-hint");
const count = document.querySelector("#ingredient-count");
const feedback = document.querySelector("#feedback");
const servingsValue = document.querySelector("#servings-value");
const servingsLess = document.querySelector("#servings-less");
const servingsMore = document.querySelector("#servings-more");
const findButton = document.querySelector("#find-recipes");
const results = document.querySelector("#results");
const resultsLead = document.querySelector("#results-lead");
const recipeList = document.querySelector("#recipe-list");
const resultsTitle = document.querySelector("#results-title");
const resultsActions = document.querySelector("#results-actions");
const tryAnotherButton = document.querySelector("#try-another");
const ingredientsPanel = document.querySelector("#ingredients-panel");
const describePanel = document.querySelector("#describe-panel");
const briefInput = document.querySelector("#brief");
const aiOptions = document.querySelector("#ai-options");
const calorieInput = document.querySelector("#max-calories");
const pantryNote = document.querySelector(".pantry-note");
const pexelsNote = document.querySelector("#pexels-note");
const dialog = document.querySelector("#recipe-dialog");
const sheetContent = document.querySelector("#sheet-content");

/* ---------- State of this visit (kept until the tab closes) ---------- */

const state = {
  ingredients: [],
  servings: 2,
  source: "spoonacular",
  mode: "ingredients", // or "describe" (local AI only)
  brief: "",
  style: "easy",
  quick: false,
  diets: [],
  maxCalories: null
};

// Titles the AI already suggested for the current inputs ("Try another recipe").
let exclude = [];

function loadVisit() {
  try {
    const saved = JSON.parse(sessionStorage.getItem(VISIT_KEY));
    if (!saved) return;
    if (Array.isArray(saved.ingredients)) {
      state.ingredients = saved.ingredients
        .filter((item) => item && typeof item.name === "string" && item.name)
        .map((item) => ({ name: item.name.slice(0, 50), flagged: Boolean(item.flagged) }));
    }
    if (SOURCES.includes(saved.source)) state.source = saved.source;
    if (MODES.includes(saved.mode)) state.mode = saved.mode;
    if (typeof saved.brief === "string") state.brief = saved.brief.slice(0, 500);
    if (STYLES.includes(saved.style)) state.style = saved.style;
    state.quick = saved.quick === true;
    if (Array.isArray(saved.diets)) state.diets = saved.diets.filter((d) => DIETS.includes(d));
    if (Number.isInteger(saved.maxCalories)) state.maxCalories = saved.maxCalories;
    if (Number.isInteger(saved.servings)) {
      state.servings = Math.min(MAX_SERVINGS, Math.max(1, saved.servings));
    }
  } catch (error) {
    // Storage blocked or broken data: start with an empty list.
  }
}

function saveVisit() {
  try {
    sessionStorage.setItem(VISIT_KEY, JSON.stringify(state));
  } catch (error) {
    // The list still works for this page view.
  }
}

/* ---------- Small helpers ---------- */

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function normalize(value) {
  return value.trim().toLowerCase().replace(/\s+/g, " ");
}

function plural(number, word) {
  return `${number} ${word}${number === 1 ? "" : "s"}`;
}

function setFeedback(text, isError = false) {
  feedback.textContent = text;
  feedback.classList.toggle("is-error", isError);
  feedback.classList.remove("is-fresh");
  void feedback.offsetWidth; // restart the fade
  if (text) feedback.classList.add("is-fresh");
}

/* ---------- Ingredient list ---------- */

let knownNames = new Set();

function renderSuggestions() {
  const taken = new Set(state.ingredients.map((item) => normalize(item.name)));
  const open = SUGGESTIONS.filter((name) => !taken.has(name)).slice(0, SUGGESTIONS_SHOWN);

  suggestionList.replaceChildren();
  open.forEach((name) => {
    const item = el("li");
    const button = el("button", "suggestion", name);
    button.type = "button";
    button.setAttribute("aria-label", `Add ${name}`);
    button.addEventListener("click", () => addIngredients(name, false));
    item.append(button);
    suggestionList.append(item);
  });
  suggestionList.parentElement.hidden = open.length === 0;
}

function renderIngredients() {
  chipList.replaceChildren();
  count.textContent = plural(state.ingredients.length, "ingredient");
  emptyState.hidden = state.ingredients.length > 0;
  flagHint.hidden = state.ingredients.length === 0;

  state.ingredients.forEach((ingredient, index) => {
    const chip = el("li", "chip");
    if (ingredient.flagged) chip.classList.add("is-flagged");
    if (!knownNames.has(ingredient.name)) chip.classList.add("is-new");

    const toggle = el("button", "chip-name");
    toggle.type = "button";
    toggle.setAttribute("aria-pressed", String(ingredient.flagged));
    toggle.title = ingredient.flagged ? "Remove use first" : "Mark as use first";
    toggle.append(el("span", "chip-dot"), el("span", "", ingredient.name));
    if (ingredient.flagged) toggle.append(el("span", "chip-flag", "Use first"));
    toggle.addEventListener("click", () => {
      ingredient.flagged = !ingredient.flagged;
      saveVisit();
      renderIngredients();
      setFeedback(
        ingredient.flagged
          ? `${ingredient.name} is marked use first.`
          : `${ingredient.name} is no longer marked use first.`
      );
      chipList.children[index].querySelector(".chip-name").focus();
    });

    const remove = el("button", "chip-remove", "×");
    remove.type = "button";
    remove.setAttribute("aria-label", `Remove ${ingredient.name}`);
    remove.addEventListener("click", () => {
      state.ingredients.splice(index, 1);
      saveVisit();
      renderIngredients();
      setFeedback(`${ingredient.name} removed.`);
      input.focus();
    });

    chip.append(toggle, remove);
    chipList.append(chip);
  });

  knownNames = new Set(state.ingredients.map((item) => item.name));
  renderSuggestions();
}

// Accepts one name or several separated by commas.
function addIngredients(text, focusInput = true) {
  const names = text.split(/[,;\n]/).map((name) => name.trim().replace(/\s+/g, " ")).filter(Boolean);

  if (names.length === 0) {
    setFeedback("Type an ingredient, then press Add.", true);
    input.focus();
    return;
  }

  const added = [];
  const refused = [];
  names.forEach((name) => {
    const exists = state.ingredients.some((item) => normalize(item.name) === normalize(name));
    if (exists) {
      refused.push(`${name} is already on your list`);
    } else if (!/^[\p{L}][\p{L} '’-]*$/u.test(name)) {
      refused.push(`“${name}” is not an ingredient name. Use letters only`);
    } else if (name.length > 50) {
      refused.push(`“${name.slice(0, 20)}…” is too long`);
    } else {
      state.ingredients.push({ name: name.toLowerCase(), flagged: false });
      added.push(name.toLowerCase());
    }
  });

  if (added.length) {
    saveVisit();
    renderIngredients();
  }
  if (refused.length) {
    setFeedback(`${refused.join(". ")}.`, true);
  } else {
    setFeedback(`${added.join(", ")} added.`);
    input.value = "";
  }
  if (focusInput) input.focus();
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  addIngredients(input.value);
});

/* ---------- Servings ---------- */

function renderServings() {
  servingsValue.textContent = state.servings;
  servingsLess.disabled = state.servings <= 1;
  servingsMore.disabled = state.servings >= MAX_SERVINGS;
}

function changeServings(step) {
  state.servings = Math.min(MAX_SERVINGS, Math.max(1, state.servings + step));
  saveVisit();
  renderServings();
}

servingsLess.addEventListener("click", () => changeServings(-1));
servingsMore.addEventListener("click", () => changeServings(1));

/* ---------- Recipe source: database or local AI ---------- */

// Loads the AI model while the user is still typing, so the first recipe starts sooner.
let warmedUp = false;
function warmUpAI() {
  if (warmedUp) return;
  warmedUp = true;
  fetch("/api/ai-warmup", { method: "POST" }).catch(() => { warmedUp = false; });
}

const sourceButtons = document.querySelectorAll(".source-switch [data-source]");

// "Describe it" only works with the AI; the database needs an ingredient list.
function useAI() {
  return state.mode === "describe" || state.source === "ai";
}

function renderSource() {
  sourceButtons.forEach((button) => {
    const database = button.dataset.source === "spoonacular";
    const selected = button.dataset.source === (useAI() ? "ai" : "spoonacular");
    button.setAttribute("aria-checked", String(selected));
    button.tabIndex = selected ? 0 : -1;
    button.disabled = database && state.mode === "describe";
    button.querySelector(".source-note").textContent = database
      ? (state.mode === "describe" ? "Needs an ingredient list" : "Real recipes with photos")
      : (state.mode === "describe" ? "Written for your description" : "Written for your list, takes longer");
  });
  aiOptions.hidden = !useAI();
  if (useAI()) warmUpAI();
  pantryNote.hidden = state.mode === "describe";
  findButton.querySelector(".button-label").textContent = useAI() ? "Generate recipe" : "Find recipes";
}

sourceButtons.forEach((button) => {
  button.addEventListener("click", () => {
    state.source = button.dataset.source;
    saveVisit();
    renderSource();
  });
});

/* ---------- Start by ingredients or by a description ---------- */

const modeButtons = document.querySelectorAll(".mode-tabs [data-mode]");

function renderMode() {
  modeButtons.forEach((button) => {
    const selected = button.dataset.mode === state.mode;
    button.setAttribute("aria-checked", String(selected));
    button.tabIndex = selected ? 0 : -1;
  });
  ingredientsPanel.hidden = state.mode === "describe";
  describePanel.hidden = state.mode !== "describe";
  briefInput.value = state.brief;
  renderSource();
}

modeButtons.forEach((button) => {
  button.addEventListener("click", () => {
    state.mode = button.dataset.mode;
    exclude = [];
    saveVisit();
    renderMode();
    setFeedback("");
    (state.mode === "describe" ? briefInput : input).focus();
  });
});

briefInput.addEventListener("input", () => {
  state.brief = briefInput.value;
  exclude = [];
  saveVisit();
});

/* ---------- AI options: style, time, diets, calories ---------- */

function renderOptions() {
  document.querySelectorAll(".segmented[data-option]").forEach((group) => {
    const current = String(state[group.dataset.option]);
    group.querySelectorAll("[data-value]").forEach((button) => {
      const selected = button.dataset.value === current;
      button.setAttribute("aria-checked", String(selected));
      button.tabIndex = selected ? 0 : -1;
    });
  });
  document.querySelectorAll(".diet-chip").forEach((chip) => {
    chip.setAttribute("aria-pressed", String(state.diets.includes(chip.dataset.diet)));
  });
  calorieInput.value = state.maxCalories ?? "";
}

document.querySelectorAll(".segmented[data-option]").forEach((group) => {
  group.querySelectorAll("[data-value]").forEach((button) => {
    button.addEventListener("click", () => {
      const option = group.dataset.option;
      state[option] = option === "quick" ? button.dataset.value === "true" : button.dataset.value;
      exclude = [];
      saveVisit();
      renderOptions();
    });
  });
});

document.querySelectorAll(".diet-chip").forEach((chip) => {
  chip.addEventListener("click", () => {
    const diet = chip.dataset.diet;
    state.diets = state.diets.includes(diet)
      ? state.diets.filter((d) => d !== diet)
      : [...state.diets, diet];
    exclude = [];
    saveVisit();
    renderOptions();
  });
});

calorieInput.addEventListener("change", () => {
  const value = Math.round(Number(calorieInput.value));
  state.maxCalories = calorieInput.value && value >= 100 && value <= 3000 ? value : null;
  if (calorieInput.value && state.maxCalories === null) {
    setFeedback("Max calories must be between 100 and 3000.", true);
  }
  exclude = [];
  saveVisit();
  renderOptions();
});

/* ---------- Recipes ---------- */

function buildRequest() {
  const groceries = state.ingredients.map((item) => ({ name: item.name, flagged: item.flagged }));
  if (!useAI()) return { groceries, servings: state.servings, language: "en" };
  return {
    mode: state.mode,
    groceries: state.mode === "ingredients" ? groceries : [],
    brief: state.mode === "describe" ? state.brief.trim() : "",
    servings: state.servings,
    style: state.style,
    diets: state.diets,
    quick: state.quick,
    max_calories: state.maxCalories,
    exclude
  };
}

const UNCOUNTED = new Set(["pinch", "pinches", "dash", "dashes", "serving", "servings"]);

function formatAmount(ingredient) {
  if (!ingredient.amount) return "";
  if (UNCOUNTED.has((ingredient.unit || "").toLowerCase())) {
    return /^(pinch|dash)/i.test(ingredient.unit) ? `a ${ingredient.unit.replace(/e?s$/i, "")}` : "to taste";
  }
  const amount = ingredient.amount >= 10
    ? Math.round(ingredient.amount)
    : Math.round(ingredient.amount * 10) / 10;
  return `${amount} ${ingredient.unit || ""}`.trim();
}

function metaItems(recipe, total = false) {
  const items = [];
  if (recipe.ready_in_minutes) items.push(total ? `${recipe.ready_in_minutes} min total` : `${recipe.ready_in_minutes} min`);
  items.push(plural(recipe.servings, "serving"));
  if (recipe.difficulty) items.push(recipe.difficulty);
  if (recipe.nutrition) items.push(`${recipe.nutrition.calories} kcal`);
  return items;
}

function photo(recipe, className) {
  const frame = el("div", className);
  const fallback = () => {
    frame.classList.add("is-empty");
    frame.replaceChildren(el("span", "", recipe.title.trim().charAt(0).toUpperCase()));
  };

  if (!recipe.image_url) {
    fallback();
    return frame;
  }
  const image = el("img");
  image.alt = "";
  image.loading = "lazy";
  image.addEventListener("error", fallback);
  image.src = recipe.image_url;
  frame.append(image);

  // Pexels asks to credit the photographer and link to the photo.
  const credit = recipe.image_credit;
  if (credit && credit.photographer) {
    const link = el("a", "photo-credit", `Photo: ${credit.photographer} / Pexels`);
    link.href = credit.page_url || credit.photographer_url || "https://www.pexels.com";
    link.target = "_blank";
    link.rel = "noopener";
    frame.append(link);
  }
  return frame;
}

function usesList(recipe) {
  const list = el("ul", "uses");
  list.setAttribute("aria-label", "Uses from your fridge");
  recipe.uses.forEach((name) => {
    const item = el("li", "use", name);
    if (recipe.uses_flagged.includes(name)) item.classList.add("is-flagged");
    list.append(item);
  });
  return list;
}

function renderSkeletons() {
  const ai = useAI();
  resultsActions.hidden = true;
  pexelsNote.hidden = true;
  recipeList.replaceChildren();
  recipeList.setAttribute("aria-busy", "true");
  for (let i = 0; i < (ai ? 1 : MAX_RECIPES); i += 1) {
    const card = el("div", "recipe-card is-skeleton");
    card.style.setProperty("--i", i);
    card.setAttribute("aria-hidden", "true");
    const body = el("div", "recipe-body");
    body.append(el("div", "bone"), el("div", "bone is-short"), el("div", "bone is-tiny"));
    card.append(el("div", "recipe-photo"), body);
    recipeList.append(card);
  }
  resultsLead.textContent = ai
    ? "The local AI is writing a recipe. This can take a minute…"
    : "Checking every recipe against your list…";
  results.hidden = false;
}

function listWords(words) {
  if (words.length < 2) return words.join("");
  return `${words.slice(0, -1).join(", ")} or ${words[words.length - 1]}`;
}

function renderNotice(title, text, alsoNeed = []) {
  recipeList.removeAttribute("aria-busy");
  const notice = el("div", "notice");
  notice.append(el("h3", "", title), el("p", "", text));
  if (alsoNeed.length) {
    notice.append(el("p", "notice-hint", `Recipes that come close also need ${listWords(alsoNeed)}.`));
  }
  recipeList.replaceChildren(notice);
  resultsLead.textContent = "";
  results.hidden = false;
}

/* A picture for an AI recipe: a Pexels photo or a locally generated image, fetched after the
   recipe is shown so it never holds the recipe up. */
async function paintPicture(recipe, card) {
  const frame = card.querySelector(".recipe-photo");
  const note = el("span", "painting-note", "Finding a picture…");
  frame.classList.add("is-painting");
  frame.append(note);

  try {
    const response = await fetch("/api/recipe-image", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        title: recipe.title,
        ingredients: recipe.ingredients.filter((item) => !item.pantry).map((item) => item.name)
      }),
      signal: AbortSignal.timeout(IMAGE_TIMEOUT_MS)
    });
    const data = await response.json();
    if (!data.image_url) throw new Error(data.message || "No picture");
    recipe.image_url = data.image_url; // the recipe sheet shows it from now on
    if (data.photographer) {
      recipe.image_credit = {
        photographer: data.photographer,
        photographer_url: data.photographer_url,
        page_url: data.page_url
      };
      pexelsNote.hidden = false;
    }
    if (card.isConnected) frame.replaceWith(photo(recipe, "recipe-photo"));
  } catch (error) {
    console.warn("No picture:", error);
    // Say why instead of failing silently, e.g. "Run: ollama pull x/flux2-klein".
    note.textContent = error.name === "TimeoutError" ? "The picture took too long." : error.message;
    note.classList.add("is-error");
  } finally {
    frame.classList.remove("is-painting");
  }
}

function renderRecipes(recipes, message) {
  recipeList.removeAttribute("aria-busy");
  recipeList.replaceChildren();

  recipes.slice(0, MAX_RECIPES).forEach((recipe, index) => {
    const card = el("article", "recipe-card");
    card.style.setProperty("--i", index);

    const body = el("div", "recipe-body");
    const title = el("h3", "recipe-title");
    const open = el("button", "recipe-open", recipe.title);
    open.type = "button";
    open.addEventListener("click", () => openRecipe(recipe));
    title.append(open);

    const meta = el("ul", "meta");
    metaItems(recipe).forEach((text) => meta.append(el("li", "", text)));

    body.append(title, meta);
    if (recipe.description) body.append(el("p", "recipe-description", recipe.description));
    if (recipe.uses.length) body.append(usesList(recipe));
    body.append(el("span", "recipe-more", "View recipe"));

    card.append(photo(recipe, "recipe-photo"), body);
    recipeList.append(card);
    if (recipe.id < 0 && !recipe.image_url) paintPicture(recipe, card); // AI recipe
  });

  const ai = recipes.some((recipe) => recipe.ai);
  let base = "Each one needs only what is on your list, plus pantry basics.";
  if (ai) {
    base = state.mode === "describe"
      ? "Written by the local AI for your description. Check it before you cook: AI can make mistakes and does not know your allergies."
      : "Uses only what is on your list, plus pantry basics. Check it before you cook: AI can make mistakes.";
  }
  resultsLead.textContent = message ? `${message} ${base}` : base;
  resultsActions.hidden = !ai;
  results.hidden = false;
}

function ingredientRows(items) {
  const list = el("ul", "ingredient-rows");
  items.forEach((ingredient) => {
    const row = el("li", ingredient.pantry ? "is-pantry" : "");
    const name = el("span", "ingredient-row-name", ingredient.name);
    if (ingredient.pantry) name.append(el("span", "pantry-tag", "pantry"));
    row.append(name, el("span", "ingredient-row-amount", formatAmount(ingredient)));
    list.append(row);
  });
  return list;
}

function nutritionGrid(nutrition) {
  const grid = el("dl", "nutrition");
  [
    ["Calories", `${nutrition.calories} kcal`],
    ["Protein", `${nutrition.protein} g`],
    ["Fat", `${nutrition.fat} g`],
    ["Carbs", `${nutrition.carbs} g`]
  ].forEach(([label, value]) => {
    const item = el("div", "nutrition-item");
    item.append(el("dt", "", label), el("dd", "", value));
    grid.append(item);
  });
  return grid;
}

function openRecipe(recipe) {
  const header = el("div", "sheet-header");
  const title = el("h2", "sheet-title", recipe.title);
  title.id = "sheet-title";
  header.append(title);
  if (recipe.description) header.append(el("p", "sheet-description", recipe.description));
  const meta = el("ul", "meta");
  const split = Boolean(recipe.prep_minutes || recipe.cook_minutes);
  if (split) {
    meta.append(el("li", "", `Prep ${recipe.prep_minutes ?? 0} min`));
    meta.append(el("li", "", `Cook ${recipe.cook_minutes ?? 0} min`));
  }
  metaItems(recipe, split).forEach((text) => meta.append(el("li", "", text)));
  if (recipe.appliances.length) meta.append(el("li", "", `Needs ${recipe.appliances.join(", ")}`));
  header.append(meta);
  if (recipe.nutrition) {
    header.append(nutritionGrid(recipe.nutrition));
    header.append(el("p", "sheet-small", "Nutrition per serving, estimated by the AI."));
  }

  const ingredients = el("section", "sheet-ingredients");
  ingredients.append(el("h3", "", "Ingredients"));
  const components = [...new Set(recipe.ingredients.map((item) => item.component || ""))];
  if (components.length > 1) {
    components.forEach((component) => {
      ingredients.append(el("h4", "component-title", component || "Other"));
      ingredients.append(ingredientRows(recipe.ingredients.filter((i) => (i.component || "") === component)));
    });
  } else {
    ingredients.append(ingredientRows(recipe.ingredients));
  }

  const steps = el("section", "sheet-steps");
  steps.append(el("h3", "", "Steps"));
  const stepList = el("ol", "step-list");
  if (recipe.step_details && recipe.step_details.length) {
    recipe.step_details.forEach((step) => {
      const item = el("li");
      if (step.title || step.minutes) {
        const head = el("span", "step-head", step.title || "");
        if (step.minutes) head.append(el("span", "step-minutes", `${step.minutes} min`));
        item.append(head);
      }
      item.append(el("span", "step-text", step.text));
      stepList.append(item);
    });
  } else {
    recipe.steps.forEach((step) => stepList.append(el("li", "", step)));
  }
  steps.append(stepList);

  if (recipe.chef_note) {
    const note = el("aside", "chef-note");
    note.append(el("h4", "", "Chef’s note"), el("p", "", recipe.chef_note));
    steps.append(note);
  }
  if (recipe.tips && recipe.tips.length) {
    const tips = el("section", "sheet-extra");
    tips.append(el("h4", "", "Tips"));
    const list = el("ul", "tip-list");
    recipe.tips.forEach((tip) => list.append(el("li", "", tip)));
    tips.append(list);
    steps.append(tips);
  }
  if (recipe.storage) {
    const storage = el("section", "sheet-extra");
    storage.append(el("h4", "", "Storage"), el("p", "", recipe.storage));
    steps.append(storage);
  }

  if (recipe.source_url && /^https?:\/\//.test(recipe.source_url)) {
    const source = el("a", "sheet-source", "Open the original recipe");
    source.href = recipe.source_url;
    source.target = "_blank";
    source.rel = "noopener";
    steps.append(source);
  }

  const columns = el("div", "sheet-columns");
  columns.append(ingredients, steps);

  sheetContent.replaceChildren(photo(recipe, "sheet-photo"), header, columns);
  dialog.showModal();
  dialog.scrollTop = 0;
}

dialog.addEventListener("click", (event) => {
  if (event.target === dialog) dialog.close(); // click on the backdrop
});

async function findRecipes(another = false) {
  if (state.mode === "describe" && state.brief.trim().length < MIN_BRIEF) {
    setFeedback("Describe in a few words what you would like to cook.", true);
    briefInput.focus();
    return;
  }
  if (state.mode === "ingredients" && state.ingredients.length === 0) {
    setFeedback("Add at least one ingredient first.", true);
    input.focus();
    return;
  }
  if (!another) exclude = [];
  resultsTitle.textContent = state.mode === "describe" ? "Your recipe." : "Recipes from your fridge.";

  findButton.disabled = true;
  findButton.classList.add("is-loading");
  setFeedback("");
  renderSkeletons();
  results.scrollIntoView({ behavior: "smooth", block: "start" });

  const controller = new AbortController();
  const ai = useAI();
  tryAnotherButton.disabled = true;
  const timer = setTimeout(() => controller.abort(), ai ? AI_TIMEOUT_MS : REQUEST_TIMEOUT_MS);

  try {
    const response = await fetch(ai ? "/api/generate-ai" : "/api/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(buildRequest()),
      signal: controller.signal
    });
    if (response.status === 422) {
      const detail = await response.json().catch(() => ({}));
      const reason = Array.isArray(detail.detail) ? detail.detail[0]?.msg : "";
      renderNotice("Please check your input.", (reason || "Something in the form is not valid.").replace(/^Value error, /, ""));
      return;
    }
    if (!response.ok) throw new Error(`HTTP ${response.status}`);

    const data = await response.json();
    if (!Array.isArray(data.recipes)) throw new Error("Unreadable answer");

    if (data.failed) {
      renderNotice("Recipes can’t be loaded right now.", data.message || "Try again in a minute.");
    } else if (data.recipes.length === 0) {
      renderNotice(
        "Nothing fits yet.",
        data.message || "Add one or two more ingredients and try again.",
        Array.isArray(data.also_need) ? data.also_need.slice(0, 3) : []
      );
    } else {
      data.recipes.forEach((recipe) => {
        if (recipe.ai && !exclude.includes(recipe.title)) exclude.push(recipe.title);
      });
      exclude = exclude.slice(-10);
      renderRecipes(data.recipes, data.message);
    }
  } catch (error) {
    console.error(error);
    const preview = location.hostname.endsWith("github.io");
    renderNotice(
      "Recipes can’t be loaded right now.",
      preview
        ? "This preview shows the page only. Recipe search needs the Leftover server, which does not run here."
        : "Try again in a minute."
    );
  } finally {
    clearTimeout(timer);
    tryAnotherButton.disabled = false;
    findButton.disabled = false;
    findButton.classList.remove("is-loading");
  }
}

findButton.addEventListener("click", () => findRecipes(false));
tryAnotherButton.addEventListener("click", () => findRecipes(true)); // a different dish, same inputs

/* ---------- Page chrome ---------- */

const nav = document.querySelector(".nav");
const onScroll = () => nav.classList.toggle("is-scrolled", window.scrollY > 8);
window.addEventListener("scroll", onScroll, { passive: true });
onScroll();

if ("IntersectionObserver" in window) {
  const observer = new IntersectionObserver((entries) => {
    entries.forEach((entry) => {
      if (entry.isIntersecting) {
        entry.target.classList.add("is-visible");
        observer.unobserve(entry.target);
      }
    });
  }, { threshold: 0.15 });
  document.querySelectorAll(".reveal").forEach((node) => observer.observe(node));
} else {
  document.querySelectorAll(".reveal").forEach((node) => node.classList.add("is-visible"));
}

loadVisit();
knownNames = new Set(state.ingredients.map((item) => item.name)); // no pop-in on reload
renderIngredients();
renderServings();
renderOptions();
renderMode(); // also renders the source switch
