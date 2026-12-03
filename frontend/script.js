// Leftover: step 1 of every visit is the kitchen (basics and appliances, remembered on this
// device); step 2 is the grocery list with quantity and unit. The page asks the local AI for
// three different recipes (POST /api/ai-ideas, then /api/generate-ai) and shows them.

const MAX_RECIPES = 3;
const MAX_SERVINGS = 6; // FR-43
const DEFAULT_SERVINGS = 1; // FR-44
// The server waits at most 60 s for one answer and retries only within 30 s (SDD AD-4).
const AI_TIMEOUT_MS = 100000;
const IMAGE_TIMEOUT_MS = 30000;
const STYLES = ["easy", "gourmet"];
const DIETS = ["vegan", "vegetarian", "gluten-free", "dairy-free", "keto", "low-carb"];
const UNITS = ["piece", "g", "kg", "ml", "l"]; // FR-22
const BASICS = [
  ["oil", "Oil"], ["salt", "Salt"], ["sugar", "Sugar"], ["pepper", "Pepper"], ["flour", "Flour"],
  ["butter", "Butter"], ["vinegar", "Vinegar"], ["water", "Water"], ["spices", "Dried herbs & spices"]
]; // FR-2
const APPLIANCES = [
  ["stove", "Stove"], ["oven", "Oven"], ["microwave", "Microwave"], ["pan", "Pan"], ["pot", "Pot"],
  ["blender", "Blender"]
]; // FR-3
// Preselected at the first visit: what most kitchens have.
const DEFAULT_KITCHEN = {
  basics: BASICS.map(([key]) => key),
  appliances: ["stove", "oven", "pan", "pot"]
};
const KITCHEN_KEY = "leftover.kitchen"; // localStorage: remembered on this device (FR-50)
const PROVIDER_SITES = { Pixabay: "https://pixabay.com", Pexels: "https://www.pexels.com" };

// Texts for the cooking animation (leftover-cooking.js) while recipes load.
const AI_COOKING = {
  messages: [
    "Planning three different dishes…",
    "Chopping up some ideas…",
    "Letting the flavours simmer…",
    "Writing the steps…"
  ],
  minVisible: 900,
  slowAfter: 4000,
  slowNote: "The local AI runs on your own computer, so the first recipe can take a minute."
};
const Cooking = window.LeftoverAnimations; // undefined if leftover-cooking.js is missing
const VISIT_KEY = "leftover.visit";
// Quick add: name and the unit it is usually counted in.
const SUGGESTIONS = [
  ["eggs", "piece"], ["spinach", "g"], ["rice", "g"], ["tomatoes", "piece"], ["cheese", "g"],
  ["chicken", "g"], ["potatoes", "piece"], ["pasta", "g"], ["onion", "piece"], ["milk", "ml"],
  ["mushrooms", "g"], ["carrots", "piece"]
];
const SUGGESTIONS_SHOWN = 6;

const form = document.querySelector("#ingredient-form");
const input = document.querySelector("#ingredient-input");
const quantityInput = document.querySelector("#quantity-input");
const unitInput = document.querySelector("#unit-input");
const addButton = form.querySelector(".add-button");
const setupPanel = document.querySelector("#setup-panel");
const cookStep = document.querySelector("#cook-step");
const basicsList = document.querySelector("#basics-list");
const appliancesList = document.querySelector("#appliances-list");
const setupDoneButton = document.querySelector("#setup-done");
const kitchenText = document.querySelector("#kitchen-text");
const changeKitchenButton = document.querySelector("#change-kitchen");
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
const briefInput = document.querySelector("#brief");
const calorieInput = document.querySelector("#max-calories");
const photoNote = document.querySelector("#photo-note");
const dialog = document.querySelector("#recipe-dialog");
const sheetContent = document.querySelector("#sheet-content");

/* ---------- State of this visit (kept until the tab closes) ---------- */

const state = {
  ingredients: [], // { name, quantity, unit, flagged }
  servings: DEFAULT_SERVINGS,
  brief: "", // optional wish, e.g. "for a birthday party"
  style: "easy",
  quick: false,
  diets: [],
  maxCalories: null,
  setupDone: false // step 1 done in this visit (FR-1)
};

// Basics and appliances: remembered on this device, not only for the visit (FR-50).
const kitchen = {
  basics: [...DEFAULT_KITCHEN.basics],
  appliances: [...DEFAULT_KITCHEN.appliances]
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
        .map((item) => ({
          name: item.name.slice(0, 50),
          quantity: typeof item.quantity === "number" ? item.quantity : null,
          unit: UNITS.includes(item.unit) ? item.unit : "",
          flagged: Boolean(item.flagged)
        }));
    }
    if (typeof saved.brief === "string") state.brief = saved.brief.slice(0, 300);
    state.setupDone = saved.setupDone === true;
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

function loadKitchen() {
  try {
    const saved = JSON.parse(localStorage.getItem(KITCHEN_KEY));
    if (!saved) return;
    const keys = (list) => list.map(([key]) => key);
    if (Array.isArray(saved.basics)) {
      kitchen.basics = saved.basics.filter((key) => keys(BASICS).includes(key));
    }
    if (Array.isArray(saved.appliances)) {
      kitchen.appliances = saved.appliances.filter((key) => keys(APPLIANCES).includes(key));
    }
  } catch (error) {
    // Storage blocked or broken data: keep the defaults.
  }
}

function saveKitchen() {
  try {
    localStorage.setItem(KITCHEN_KEY, JSON.stringify(kitchen));
  } catch (error) {
    // The selection still works for this visit.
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

/* ---------- Step 1: kitchen basics and appliances ---------- */

function toggleList(list, options, selected) {
  list.replaceChildren();
  options.forEach(([key, label]) => {
    const item = el("li");
    const button = el("button", "toggle-chip", label);
    button.type = "button";
    button.setAttribute("aria-pressed", String(selected.includes(key)));
    button.addEventListener("click", () => {
      const index = selected.indexOf(key);
      if (index === -1) selected.push(key);
      else selected.splice(index, 1);
      button.setAttribute("aria-pressed", String(index === -1));
    });
    item.append(button);
    list.append(item);
  });
}

function labels(options, selected) {
  return options.filter(([key]) => selected.includes(key)).map(([, label]) => label.toLowerCase());
}

function renderKitchen() {
  toggleList(basicsList, BASICS, kitchen.basics);
  toggleList(appliancesList, APPLIANCES, kitchen.appliances);
  const basics = labels(BASICS, kitchen.basics);
  const appliances = labels(APPLIANCES, kitchen.appliances);
  kitchenText.textContent =
    `Basics: ${basics.length ? basics.join(", ") : "none"}. ` +
    `Appliances: ${appliances.length ? appliances.join(", ") : "none"}.`;
}

function renderStep() {
  setupPanel.hidden = state.setupDone;
  cookStep.hidden = !state.setupDone;
}

setupDoneButton.addEventListener("click", () => {
  state.setupDone = true;
  exclude = [];
  saveKitchen();
  saveVisit();
  renderKitchen();
  renderStep();
  setFeedback("");
  input.focus();
});

changeKitchenButton.addEventListener("click", () => {
  state.setupDone = false;
  saveVisit();
  renderKitchen();
  renderStep();
  setFeedback("");
  basicsList.querySelector("button")?.focus();
});

/* ---------- Step 2: ingredient list with quantity and unit ---------- */

let knownNames = new Set();
let editing = -1; // index of the grocery whose amount is being changed (FR-37), or -1

function formatQuantity(item) {
  return `${Math.round(item.quantity * 100) / 100} ${item.unit}`;
}

// Why a grocery is refused (FR-8, FR-32, FR-42), or "" if it is fine. Also used again when
// the user presses generate (FR-40).
function groceryProblem(item) {
  if (item.quantity === null || item.quantity === undefined || Number.isNaN(item.quantity)) {
    return "has no quantity";
  }
  if (!(item.quantity > 0)) return "needs a quantity greater than 0";
  if (!UNITS.includes(item.unit)) return "has no unit";
  return "";
}

function renderSuggestions() {
  const taken = new Set(state.ingredients.map((item) => normalize(item.name)));
  const open = SUGGESTIONS.filter(([name]) => !taken.has(name)).slice(0, SUGGESTIONS_SHOWN);

  suggestionList.replaceChildren();
  open.forEach(([name, unit]) => {
    const item = el("li");
    const button = el("button", "suggestion", name);
    button.type = "button";
    button.setAttribute("aria-label", `Add ${name}`);
    button.addEventListener("click", () => {
      input.value = name;
      unitInput.value = unit;
      quantityInput.focus();
      setFeedback(unit === "piece" ? `How many ${name} do you have?` : `How much ${name} do you have?`);
    });
    item.append(button);
    suggestionList.append(item);
  });
  suggestionList.parentElement.hidden = open.length === 0;
}

function stopEditing() {
  editing = -1;
  addButton.textContent = "Add";
  form.reset();
}

function startEditing(index) {
  const item = state.ingredients[index];
  editing = index;
  input.value = item.name;
  quantityInput.value = item.quantity ?? "";
  unitInput.value = item.unit || "";
  addButton.textContent = "Save";
  renderIngredients();
  quantityInput.focus();
  setFeedback(`Change the amount of ${item.name}, then press Save.`);
}

function renderIngredients() {
  chipList.replaceChildren();
  count.textContent = plural(state.ingredients.length, "ingredient");
  emptyState.hidden = state.ingredients.length > 0;
  flagHint.hidden = state.ingredients.length === 0;

  state.ingredients.forEach((ingredient, index) => {
    const chip = el("li", "chip");
    if (ingredient.flagged) chip.classList.add("is-flagged");
    if (index === editing) chip.classList.add("is-editing");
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

    const problem = groceryProblem(ingredient);
    const amount = el("button", "chip-amount", problem ? "add amount" : formatQuantity(ingredient));
    amount.type = "button";
    if (problem) amount.classList.add("is-missing");
    amount.setAttribute("aria-label", `Change the amount of ${ingredient.name}`);
    amount.addEventListener("click", () => startEditing(index));

    const remove = el("button", "chip-remove", "×");
    remove.type = "button";
    remove.setAttribute("aria-label", `Remove ${ingredient.name}`);
    remove.addEventListener("click", () => {
      state.ingredients.splice(index, 1);
      if (editing === index) stopEditing();
      else if (editing > index) editing -= 1;
      saveVisit();
      renderIngredients();
      setFeedback(`${ingredient.name} removed.`);
      input.focus();
    });

    chip.append(toggle, amount, remove);
    chipList.append(chip);
  });

  knownNames = new Set(state.ingredients.map((item) => item.name));
  renderSuggestions();
}

// Words for the units of FR-22 that people type in the name field ("300g spinach").
const UNIT_WORDS = {
  g: "g", gr: "g", gram: "g", grams: "g", gramm: "g",
  kg: "kg", kilo: "kg", kilos: "kg", kilogram: "kg", kilograms: "kg",
  ml: "ml", milliliter: "ml", milliliters: "ml", millilitre: "ml", millilitres: "ml",
  l: "l", liter: "l", liters: "l", litre: "l", litres: "l",
  piece: "piece", pieces: "piece", pc: "piece", pcs: "piece", x: "piece"
};
// A number ("1.000" with a dot and three digits is a thousand, F-11; "1,5" and "0.5" are
// decimals), then optionally a known unit word followed by a space or the end. Only known
// units count, so "2 müsli" stays "müsli" (D-14).
const UNIT_PATTERN = Object.keys(UNIT_WORDS).sort((a, b) => b.length - a.length).join("|");
const AMOUNT = String.raw`(\d{1,3}(?:\.\d{3})+(?![\d.,])|\d+(?:[.,]\d+)?)\s*(?:(${UNIT_PATTERN})(?=\s|$))?`;

function toNumber(text) {
  return /^\d{1,3}(\.\d{3})+$/.test(text) ? Number(text.replaceAll(".", "")) : Number(text.replace(",", "."));
}

// "3 eggs", "300g spinach", "1,5 l milk", "spinach 300 g" -> name, quantity and unit.
// Returns null when the text has no amount; unit is null when none was typed.
function parseEntry(text) {
  const forms = [
    new RegExp(`^${AMOUNT}\\s*(?:of\\s+)?(\\p{L}.*)$`, "iu"), // amount first
    new RegExp(`^(\\p{L}.*?)\\s+${AMOUNT}$`, "iu") // amount last
  ];
  for (const [index, form] of forms.entries()) {
    const match = text.match(form);
    if (!match) continue;
    const [number, word, rest] = index === 0
      ? [match[1], match[2], match[3]]
      : [match[2], match[3], match[1]];
    const unit = word ? UNIT_WORDS[word.toLowerCase()] : null; // null: no unit typed
    return { name: rest.trim(), quantity: toNumber(number), unit };
  }
  return null;
}

// Adds the grocery of the form, or saves the changed amount of the one being edited.
function addIngredient() {
  let name = input.value.trim().replace(/\s+/g, " ").toLowerCase();
  const quantityText = quantityInput.value.trim();
  let quantity = quantityText === "" ? null : Number(quantityText.replace(",", "."));
  let unit = unitInput.value;
  const typed = parseEntry(name);
  if (typed && typed.name) {
    // The amount typed with the name counts. Without a typed unit, the unit chosen in the
    // menu is used; if there is none, the grocery is refused below (FR-42, D-16).
    name = typed.name;
    quantity = typed.quantity;
    unit = typed.unit || unit;
  }
  const item = {
    name,
    quantity,
    unit,
    flagged: editing >= 0 ? state.ingredients[editing].flagged : false
  };

  if (!name) {
    setFeedback("Type an ingredient, then press Add.", true);
    input.focus();
    return;
  }
  if (!/^[\p{L}][\p{L} '’-]*$/u.test(name)) {
    setFeedback(`“${name}” is not an ingredient name. Use letters only.`, true);
    input.focus();
    return;
  }
  const exists = state.ingredients.some((other, i) => i !== editing && normalize(other.name) === name);
  if (exists) {
    setFeedback(`${name} is already on your list. Tap its amount to change it.`, true);
    input.focus();
    return;
  }
  const problem = groceryProblem(item);
  if (problem) {
    setFeedback(
      problem === "has no unit"
        ? `Choose a unit for ${name}, or type it, e.g. “300 g ${name}”.` // D-16
        : `${name} ${problem}.`,
      true
    ); // FR-8, FR-32, FR-42 with the reason (FR-36)
    (problem === "has no unit" ? unitInput : quantityInput).focus();
    return;
  }

  const changed = editing >= 0;
  if (changed) state.ingredients[editing] = item;
  else state.ingredients.push(item);
  stopEditing();
  exclude = [];
  saveVisit();
  renderIngredients();
  setFeedback(changed ? `${name}: ${formatQuantity(item)}.` : `${name} (${formatQuantity(item)}) added.`);
  input.focus();
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  addIngredient();
});

form.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && editing >= 0) {
    stopEditing();
    renderIngredients();
    setFeedback("");
  }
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

/* ---------- Local AI ---------- */

// Loads the AI model while the user is still typing, so the first recipe starts sooner.
let warmedUp = false;
function warmUpAI() {
  if (warmedUp) return;
  warmedUp = true;
  fetch("/api/ai-warmup", { method: "POST" }).catch(() => { warmedUp = false; });
}

/* ---------- Optional wish ---------- */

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
  const groceries = state.ingredients.map((item) => ({
    name: item.name,
    quantity: item.quantity,
    unit: item.unit,
    flagged: item.flagged
  }));
  return {
    groceries,
    basics: kitchen.basics,
    appliances: kitchen.appliances,
    brief: state.brief.trim(),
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

  // Pixabay and Pexels ask to show where the photo is from and who took it.
  const credit = recipe.image_credit;
  if (credit && credit.provider) {
    const by = credit.photographer ? `${credit.photographer} / ` : "";
    const link = el("a", "photo-credit", `Photo: ${by}${credit.provider}`);
    link.href = credit.page_url || credit.photographer_url || PROVIDER_SITES[credit.provider] || "#";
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

// Opens the results area for a new search. While it loads, the cooking animation from
// leftover-cooking.js fills the recipe grid (see findAIRecipes).
function startResults() {
  resultsActions.hidden = true;
  photoNote.hidden = true;
  usedPhotos = [];
  recipeList.replaceChildren();
  recipeList.setAttribute("aria-busy", "true");
  resultsLead.textContent = "";
  results.hidden = false;
}

// Local AI, after the first recipe: placeholders for the dishes that are still being written.
function renderSlots(ideas) {
  for (let i = 0; i < MAX_RECIPES; i += 1) {
    const card = el("div", "recipe-card is-skeleton");
    card.dataset.slot = i;
    card.style.setProperty("--i", i);
    card.setAttribute("aria-hidden", "true");
    const body = el("div", "recipe-body");
    if (ideas && ideas[i]) body.append(el("p", "skeleton-title", ideas[i]));
    body.append(el("div", "bone"), el("div", "bone is-short"), el("div", "bone is-tiny"));
    card.append(el("div", "recipe-photo"), body);
    recipeList.append(card);
  }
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

/* A photo for an AI recipe, fetched after the recipe is shown so it never holds the recipe up.
   Photo requests go one after another and name the photos already on the page, so two
   similar dishes do not get the same photo. */
let photoQueue = Promise.resolve();
let usedPhotos = [];

function paintPicture(recipe, card) {
  photoQueue = photoQueue.then(() => paintPictureNow(recipe, card));
}

async function paintPictureNow(recipe, card) {
  const frame = card.querySelector(".recipe-photo");
  const note = el("span", "painting-note", "Finding a picture…");
  frame.classList.add("is-painting");
  frame.append(note);

  try {
    const response = await fetch("/api/recipe-image", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        title: recipe.title.slice(0, 120), // the server's length limits
        ingredients: recipe.ingredients
          .filter((item) => !item.pantry)
          .map((item) => item.name.slice(0, 60))
          .slice(0, 20),
        avoid: usedPhotos.slice(-10)
      }),
      signal: AbortSignal.timeout(IMAGE_TIMEOUT_MS)
    });
    const data = await response.json();
    if (!data.image_url) throw new Error(data.message || "No picture");
    recipe.image_url = data.image_url; // the recipe sheet shows it from now on
    usedPhotos.push(data.image_url);
    if (data.provider) {
      recipe.image_credit = {
        provider: data.provider,
        photographer: data.photographer,
        photographer_url: data.photographer_url,
        page_url: data.page_url
      };
      const sourceLink = photoNote.querySelector("a");
      sourceLink.textContent = `Photos provided by ${data.provider}`;
      sourceLink.href = PROVIDER_SITES[data.provider] || "#";
      photoNote.hidden = false;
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

function recipeCard(recipe, index) {
  const card = el("article", "recipe-card");
  card.style.setProperty("--i", index);
  card.dataset.slot = index;
  card.dataset.flagged = recipe.flagged_count || 0;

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
  return card;
}

function leadText(message) {
  const base = "Each one uses only what is on your list (no more than you have), your basics and " +
    "your appliances. Check them before you cook: AI can make mistakes.";
  return message ? `${message} ${base}` : base;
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

// Checked again when the user presses generate (FR-30, FR-40); every refused grocery is
// named in one message with its reason (FR-33, FR-36).
function inputIsReady() {
  if (state.ingredients.length === 0) {
    setFeedback("Add at least one ingredient first: Leftover cooks from what you have.", true);
    input.focus();
    return false;
  }
  const refused = state.ingredients
    .filter((item) => groceryProblem(item))
    .map((item) => `${item.name} ${groceryProblem(item)}`);
  if (refused.length) {
    setFeedback(`Please fix your list first: ${refused.join("; ")}. Tap the amount to add it.`, true);
    return false;
  }
  return true;
}

class InputError extends Error {}
class BusyError extends Error {} // 429: too many requests (see backend/app/services/limits.py)

async function busyError(response) {
  const data = await response.json().catch(() => ({}));
  return new BusyError(typeof data.detail === "string" ? data.detail : "Please try again in a minute.");
}

// One POST with a timeout. Returns the parsed answer; throws InputError for a 422.
async function postJSON(url, body, timeoutMs) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(timeoutMs)
  });
  if (response.status === 422) {
    const detail = await response.json().catch(() => ({}));
    const reason = Array.isArray(detail.detail) ? detail.detail[0]?.msg : "";
    throw new InputError((reason || "Something in the form is not valid.").replace(/^Value error, /, ""));
  }
  if (response.status === 429) throw await busyError(response);
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  const data = await response.json();
  if (!Array.isArray(data.recipes)) throw new Error("Unreadable answer");
  return data;
}

function renderError(error) {
  console.error(error);
  if (error instanceof InputError) {
    renderNotice("Please check your input.", error.message);
    return;
  }
  if (error instanceof BusyError) {
    renderNotice("Leftover is busy right now.", error.message);
    return;
  }
  const preview = location.hostname.endsWith("github.io");
  renderNotice(
    "Recipes can’t be loaded right now.",
    preview
      ? "This preview shows the page only. Recipe search needs the Leftover server, which does not run here."
      : "Try again in a minute."
  );
}

function renderEmpty(data) {
  if (data.failed) {
    renderNotice("Recipes can’t be loaded right now.", data.message || "Try again in a minute.");
  } else {
    renderNotice(
      "Nothing fits yet.",
      data.message || "Add one or two more ingredients and try again.",
      Array.isArray(data.also_need) ? data.also_need.slice(0, 3) : []
    );
  }
}

// Local AI: always three different recipes.
// Step 1: one short request plans three clearly different dishes (the AI sees all three at
//         once, so they do not end up as the same stew under three names).
// Step 2: the three recipes are written at the same time, each for its planned dish; every
//         card appears as soon as its recipe is ready. If planning fails, each request gets
//         its own direction ("slot") instead.
async function planIdeas(request) {
  const response = await fetch("/api/ai-ideas", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
    signal: AbortSignal.timeout(AI_TIMEOUT_MS)
  });
  if (response.status === 422) return { ideas: [] }; // the recipe requests will report it
  if (response.status === 429) throw await busyError(response);
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.json();
}

async function findAIRecipes() {
  const request = buildRequest();
  // The cooking animation runs until the first recipe is ready; the finally below makes sure
  // it is gone in every case (also after errors).
  const hideCooking = Cooking
    ? Cooking.showCooking({ ...AI_COOKING, target: recipeList })
    : Object.assign(async () => {}, { setMessages() {} });

  try {
    const plan = await planIdeas(request);
    if (plan.message && !(plan.ideas || []).length) {
      await hideCooking();
      // No dish fits the fridge (with what is missing), or the AI is not available.
      if (Array.isArray(plan.also_need) && plan.also_need.length) renderEmpty(plan);
      else renderNotice("Recipes can’t be loaded right now.", plan.message);
      return;
    }
    // Up to three planned dishes; a slot without one gets its own direction instead.
    const ideas = Array.isArray(plan.ideas) && plan.ideas.length ? plan.ideas.slice(0, MAX_RECIPES) : null;
    if (ideas) hideCooking.setMessages(ideas.map((idea) => `Cooking up ${idea}…`));

    // The first finished recipe swaps the animation for the three recipe places.
    let slotsReady = null;
    const openSlots = () => {
      slotsReady ??= hideCooking().then(() => {
        recipeList.replaceChildren();
        renderSlots(ideas);
      });
      return slotsReady;
    };

    const seen = new Set(exclude.map((title) => title.trim().toLowerCase()));
    let shown = 0;
    let empty = null;
    let failure = null;

    await Promise.all(
      Array.from({ length: MAX_RECIPES }, async (_, slot) => {
        const body = ideas && ideas[slot] ? { ...request, slot, dish: ideas[slot] } : { ...request, slot };
        let data;
        try {
          data = await postJSON("/api/generate-ai", body, AI_TIMEOUT_MS);
        } catch (error) {
          failure ??= error;
          return;
        }
        const recipe = data.recipes[0];
        if (!recipe) {
          empty ??= data;
          return;
        }
        const key = recipe.title.trim().toLowerCase();
        if (seen.has(key)) return; // the same dish twice: show it once
        seen.add(key);
        exclude.push(recipe.title.slice(0, 120));

        await openSlots();
        const card = recipeCard(recipe, slot);
        const place = recipeList.querySelector(`.is-skeleton[data-slot="${slot}"]`)
          || recipeList.querySelector(".is-skeleton");
        if (place) place.replaceWith(card);
        else recipeList.append(card);
        shown += 1;
        if (!recipe.image_url) paintPicture(recipe, card);
        resultsLead.textContent = shown < MAX_RECIPES
          ? `${shown} of ${MAX_RECIPES} recipes ready; the AI is still writing…`
          : leadText(null);
      })
    );

    exclude = exclude.slice(-10);
    await hideCooking();
    recipeList.querySelectorAll(".recipe-card.is-skeleton").forEach((node) => node.remove());
    recipeList.removeAttribute("aria-busy");
    // Recipes with more "use first" groceries come first (FR-21); same number: planned order.
    [...recipeList.querySelectorAll(".recipe-card")]
      .sort((a, b) => b.dataset.flagged - a.dataset.flagged || a.dataset.slot - b.dataset.slot)
      .forEach((card) => recipeList.append(card));

    if (shown === 0) {
      if (empty) renderEmpty(empty);
      else throw failure || new Error("No recipe");
      return;
    }
    resultsLead.textContent = shown < MAX_RECIPES
      ? leadText(`The AI managed ${shown === 1 ? "one recipe" : `${shown} recipes`} this time.`)
      : leadText(null);
    resultsActions.hidden = false;
  } finally {
    await hideCooking();
  }
}

let searching = false; // a double click must not start a second search

async function findRecipes(another = false) {
  if (searching || !inputIsReady()) return;
  searching = true;
  if (!another) exclude = [];

  findButton.disabled = true;
  tryAnotherButton.disabled = true;
  setFeedback("");
  startResults();
  results.scrollIntoView({ behavior: "smooth", block: "start" });

  try {
    await findAIRecipes();
  } catch (error) {
    renderError(error);
  } finally {
    searching = false;
    tryAnotherButton.disabled = false;
    findButton.disabled = false;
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
loadKitchen();
knownNames = new Set(state.ingredients.map((item) => item.name)); // no pop-in on reload
renderKitchen();
renderStep();
renderIngredients();
renderServings();
renderOptions();
briefInput.value = state.brief;
warmUpAI();
