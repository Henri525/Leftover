// Leftover: the page keeps the ingredient list, asks the server for recipes
// (POST /api/generate) and shows at most three of them.

const MAX_RECIPES = 3;
const MAX_SERVINGS = 6;
const REQUEST_TIMEOUT_MS = 30000;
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
const dialog = document.querySelector("#recipe-dialog");
const sheetContent = document.querySelector("#sheet-content");

/* ---------- State of this visit (kept until the tab closes) ---------- */

const state = { ingredients: [], servings: 2 };

function loadVisit() {
  try {
    const saved = JSON.parse(sessionStorage.getItem(VISIT_KEY));
    if (!saved) return;
    if (Array.isArray(saved.ingredients)) {
      state.ingredients = saved.ingredients
        .filter((item) => item && typeof item.name === "string" && item.name)
        .map((item) => ({ name: item.name.slice(0, 50), flagged: Boolean(item.flagged) }));
    }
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

/* ---------- Recipes ---------- */

function buildRequest() {
  return {
    groceries: state.ingredients.map((item) => ({ name: item.name, flagged: item.flagged })),
    servings: state.servings,
    language: "en"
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

function metaItems(recipe) {
  const items = [];
  if (recipe.ready_in_minutes) items.push(`${recipe.ready_in_minutes} min`);
  items.push(plural(recipe.servings, "serving"));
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
  recipeList.replaceChildren();
  recipeList.setAttribute("aria-busy", "true");
  for (let i = 0; i < MAX_RECIPES; i += 1) {
    const card = el("div", "recipe-card is-skeleton");
    card.style.setProperty("--i", i);
    card.setAttribute("aria-hidden", "true");
    const body = el("div", "recipe-body");
    body.append(el("div", "bone"), el("div", "bone is-short"), el("div", "bone is-tiny"));
    card.append(el("div", "recipe-photo"), body);
    recipeList.append(card);
  }
  resultsLead.textContent = "Checking every recipe against your list…";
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
    if (recipe.uses.length) body.append(usesList(recipe));
    body.append(el("span", "recipe-more", "View recipe"));

    card.append(photo(recipe, "recipe-photo"), body);
    recipeList.append(card);
  });

  const base = "Each one needs only what is on your list, plus pantry basics.";
  resultsLead.textContent = message ? `${message} ${base}` : base;
  results.hidden = false;
}

function openRecipe(recipe) {
  const header = el("div", "sheet-header");
  const title = el("h2", "sheet-title", recipe.title);
  title.id = "sheet-title";
  const meta = el("ul", "meta");
  metaItems(recipe).forEach((text) => meta.append(el("li", "", text)));
  if (recipe.appliances.length) meta.append(el("li", "", `Needs ${recipe.appliances.join(", ")}`));
  header.append(title, meta);

  const ingredients = el("section", "sheet-ingredients");
  ingredients.append(el("h3", "", "Ingredients"));
  const list = el("ul", "ingredient-rows");
  recipe.ingredients.forEach((ingredient) => {
    const row = el("li", ingredient.pantry ? "is-pantry" : "");
    const name = el("span", "ingredient-row-name", ingredient.name);
    if (ingredient.pantry) name.append(el("span", "pantry-tag", "pantry"));
    row.append(name, el("span", "ingredient-row-amount", formatAmount(ingredient)));
    list.append(row);
  });
  ingredients.append(list);

  const steps = el("section", "sheet-steps");
  steps.append(el("h3", "", "Steps"));
  const stepList = el("ol", "step-list");
  recipe.steps.forEach((step) => stepList.append(el("li", "", step)));
  steps.append(stepList);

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

async function findRecipes() {
  if (state.ingredients.length === 0) {
    setFeedback("Add at least one ingredient first.", true);
    input.focus();
    return;
  }

  findButton.disabled = true;
  findButton.classList.add("is-loading");
  setFeedback("");
  renderSkeletons();
  results.scrollIntoView({ behavior: "smooth", block: "start" });

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

  try {
    const response = await fetch("/api/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(buildRequest()),
      signal: controller.signal
    });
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
    findButton.disabled = false;
    findButton.classList.remove("is-loading");
  }
}

findButton.addEventListener("click", findRecipes);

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
