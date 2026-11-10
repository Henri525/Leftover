const ingredients = [];

const form = document.querySelector("#ingredient-form");
const input = document.querySelector("#ingredient-input");
const list = document.querySelector("#ingredient-list");
const emptyState = document.querySelector("#empty-state");
const count = document.querySelector("#ingredient-count");
const feedback = document.querySelector("#feedback");
const findRecipesButton = document.querySelector("#find-recipes");
const heroTitle = document.querySelector("#hero-title");

function setFeedback(text) {
  feedback.textContent = text;
  feedback.classList.remove("is-fresh");
  void feedback.offsetWidth; // restart the animation
  if (text) feedback.classList.add("is-fresh");
}

const DEFAULT_TITLE = "Cook with what you already have.";
const TITLE_LIMIT = 4;
let tapedBefore = new Set();
let knownChips = new Set();
let tapedChips = new Set();
let introShown = false;

function renderDefaultTitle() {
  heroTitle.classList.remove("is-long");
  if (introShown) {
    heroTitle.textContent = DEFAULT_TITLE;
    return;
  }
  introShown = true;
  heroTitle.replaceChildren();
  DEFAULT_TITLE.split(" ").forEach((word, index) => {
    const span = document.createElement("span");
    span.className = "intro-word";
    span.style.setProperty("--i", index);
    span.textContent = word;
    heroTitle.append(span, document.createTextNode(" "));
  });
}

// The headline lists what is in the fridge. "Use first" items come first
// and are shown as masking tape.
function updateHeadline() {
  if (ingredients.length === 0) {
    renderDefaultTitle();
    tapedBefore = new Set();
    return;
  }

  const sorted = [...ingredients].sort((a, b) => b.priority - a.priority);
  const shown = sorted.slice(0, TITLE_LIMIT);
  const rest = sorted.length - shown.length;

  const parts = shown.map((ingredient) => ({
    text: ingredient.name,
    taped: ingredient.priority
  }));
  if (rest > 0) {
    parts.push({ text: `${rest} more`, taped: false });
  }

  heroTitle.replaceChildren(document.createTextNode("Cook with "));

  // Each item stays on one line together with the punctuation after it.
  parts.forEach((part, index) => {
    const isLast = index === parts.length - 1;
    const before = parts.length - 2;

    if (index > 0) {
      heroTitle.append(document.createTextNode(isLast ? " and " : " "));
    }

    const item = document.createElement("span");
    item.className = "title-item";

    if (part.taped) {
      const tape = document.createElement("span");
      tape.className = "tape-word";
      if (!tapedBefore.has(part.text)) tape.classList.add("is-new");
      tape.textContent = part.text;
      item.append(tape);
    } else {
      const word = document.createElement("span");
      if (!knownChips.has(part.text)) word.className = "is-new";
      word.textContent = part.text;
      item.append(word);
    }

    if (isLast) {
      item.append(document.createTextNode("."));
    } else if (index < before) {
      item.append(document.createTextNode(","));
    }

    heroTitle.append(item);
  });

  const length = parts.reduce((sum, part) => sum + part.text.length, 10);
  heroTitle.classList.toggle("is-long", length > 34);
  tapedBefore = new Set(parts.filter((part) => part.taped).map((part) => part.text));
}

function normalize(value) {
  return value.trim().toLowerCase().replace(/\s+/g, " ");
}

function renderIngredients() {
  list.replaceChildren();

  count.textContent =
    `${ingredients.length} ${ingredients.length === 1 ? "item" : "items"}`;
  emptyState.hidden = ingredients.length > 0;
  updateHeadline();

  ingredients.forEach((ingredient, index) => {
    const chip = document.createElement("li");
    chip.className = "ingredient-chip";

    if (ingredient.priority) {
      chip.classList.add("is-priority");
      if (!tapedChips.has(ingredient.name)) chip.classList.add("is-stuck");
    } else if (!knownChips.has(ingredient.name)) {
      chip.classList.add("is-new");
    }

    const nameButton = document.createElement("button");
    nameButton.type = "button";
    nameButton.className = "ingredient-name";
    nameButton.textContent = ingredient.name;

    if (ingredient.priority) {
      const tag = document.createElement("span");
      tag.className = "use-first-tag";
      tag.textContent = "Use first";
      nameButton.append(tag);
    }

    nameButton.setAttribute(
      "aria-label",
      `${ingredient.name}, use first`
    );

    nameButton.setAttribute(
      "aria-pressed",
      String(ingredient.priority)
    );

    nameButton.title = "Mark or unmark as use first";

    nameButton.addEventListener("click", () => {
      ingredient.priority = !ingredient.priority;

      setFeedback(ingredient.priority ? `${ingredient.name} marked as use first.` : `${ingredient.name} is no longer marked as use first.`);

      renderIngredients();

      list.children[index]
        .querySelector(".ingredient-name")
        .focus();
    });

    const removeButton = document.createElement("button");
    removeButton.type = "button";
    removeButton.className = "ingredient-remove";
    removeButton.textContent = "×";

    removeButton.setAttribute(
      "aria-label",
      `Remove ${ingredient.name}`
    );

    removeButton.addEventListener("click", () => {
      ingredients.splice(index, 1);
      renderIngredients();

      setFeedback(`${ingredient.name} removed.`);
      input.focus();
    });

    chip.append(nameButton, removeButton);
    list.append(chip);
  });

  knownChips = new Set(ingredients.map((ingredient) => ingredient.name));
  tapedChips = new Set(
    ingredients.filter((ingredient) => ingredient.priority).map((i) => i.name)
  );
}

form.addEventListener("submit", (event) => {
  event.preventDefault();

  const name = input.value.trim().replace(/\s+/g, " ");

  if (!name) {
    setFeedback("Type an ingredient, then press Add.");
    input.focus();
    return;
  }

  const alreadyAdded = ingredients.some(
    (ingredient) => normalize(ingredient.name) === normalize(name)
  );

  if (alreadyAdded) {
    setFeedback(`${name} is already on your list.`);
    input.focus();
    return;
  }

  ingredients.push({
    name,
    priority: false
  });

  input.value = "";
  renderIngredients();

  setFeedback(`${name} added.`);
  input.focus();
});

// Placeholders until step 1 (basics + appliances, FR-1 to FR-3) has its own UI:
// for now we assume the user has every basic and every appliance.
const DEFAULT_BASICS = [
  "oil", "salt", "sugar", "pepper", "flour", "butter", "vinegar", "water"
];
const DEFAULT_APPLIANCES = [
  "stove", "oven", "microwave", "pan", "pot", "blender"
];

const results = document.querySelector("#results");
const recipeList = document.querySelector("#recipe-list");

// Turns the current selection into the request body for POST /api/generate.
function buildRequest() {
  return {
    groceries: ingredients.map((ingredient) => ({
      name: ingredient.name,
      flagged: ingredient.priority
    })),
    basics: DEFAULT_BASICS,
    appliances: DEFAULT_APPLIANCES,
    servings: 1,
    language: "en"
  };
}

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function formatAmount(ingredient) {
  const amount = Number.isInteger(ingredient.amount)
    ? ingredient.amount
    : ingredient.amount.toFixed(1);
  return `${amount} ${ingredient.unit}`.trim();
}

function renderSkeletons() {
  recipeList.replaceChildren();
  for (let i = 0; i < 3; i += 1) {
    const card = element("article", "recipe-card is-skeleton");
    card.style.setProperty("--i", i);
    card.setAttribute("aria-hidden", "true");
    card.append(
      element("div", "recipe-image"),
      element("div", "recipe-body")
    );
    ["skeleton-line", "skeleton-line is-short", "skeleton-line", "skeleton-line is-short"]
      .forEach((cls) => card.lastChild.append(element("div", cls)));
    recipeList.append(card);
  }
  results.hidden = false;
}

function renderRecipes(recipes) {
  recipeList.replaceChildren();

  recipes.forEach((recipe, index) => {
    const card = element("article", "recipe-card");
    card.style.setProperty("--i", index);

    if (recipe.image_url) {
      const image = element("img", "recipe-image");
      image.src = recipe.image_url;
      image.alt = recipe.title;
      image.loading = "lazy";
      card.append(image);
    }

    const body = element("div", "recipe-body");

    if (recipe.flagged_count) {
      body.append(element(
        "span",
        "recipe-tag",
        `Uses ${recipe.flagged_count} use-first ${recipe.flagged_count === 1 ? "item" : "items"}`
      ));
    }

    body.append(element("h3", "recipe-title", recipe.title));

    const meta = element("ul", "recipe-meta");
    meta.append(element("li", "", `Serves ${recipe.servings}`));
    if (recipe.appliances.length) {
      const appliances = recipe.appliances.join(", ");
      meta.append(element("li", "", appliances[0].toUpperCase() + appliances.slice(1)));
    }
    body.append(meta);

    body.append(element("h4", "recipe-subtitle", "Ingredients"));
    const ingredientList = element("ul", "recipe-ingredients");
    recipe.ingredients.forEach((ingredient) => {
      ingredientList.append(
        element("li", "", `${formatAmount(ingredient)} ${ingredient.name}`.trim())
      );
    });
    body.append(ingredientList);

    if (recipe.steps.length) {
      body.append(element("h4", "recipe-subtitle", "Steps"));
      const stepList = element("ol", "recipe-steps");
      recipe.steps.forEach((step) => stepList.append(element("li", "", step)));
      body.append(stepList);
    }

    card.append(body);
    recipeList.append(card);
  });

  results.hidden = recipes.length === 0;
}

findRecipesButton.addEventListener("click", async () => {
  if (ingredients.length === 0) {
    setFeedback("Add at least one ingredient to find recipes.");
    input.focus();
    return;
  }

  findRecipesButton.disabled = true;
  findRecipesButton.classList.add("is-loading");
  setFeedback("");
  renderSkeletons();
  results.scrollIntoView({ behavior: "smooth", block: "start" });

  try {
    const response = await fetch("/api/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(buildRequest())
    });

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }

    const data = await response.json();
    renderRecipes(data.recipes);
    setFeedback(data.message || "");
  } catch (error) {
    console.error(error);
    renderRecipes([]);
    setFeedback("Recipes can’t be loaded right now. Try again in a minute.");
  } finally {
    findRecipesButton.disabled = false;
    findRecipesButton.classList.remove("is-loading");
  }
});

renderIngredients();
