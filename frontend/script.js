const ingredients = [];

const form = document.querySelector("#ingredient-form");
const input = document.querySelector("#ingredient-input");
const list = document.querySelector("#ingredient-list");
const emptyState = document.querySelector("#empty-state");
const count = document.querySelector("#ingredient-count");
const feedback = document.querySelector("#feedback");
const findRecipesButton = document.querySelector("#find-recipes");
const heroTitle = document.querySelector("#hero-title");

const DEFAULT_TITLE = "Cook with what you already have.";
const TITLE_LIMIT = 4;
let tapedBefore = new Set();

// The headline lists what is in the fridge. "Use first" items come first
// and are shown as masking tape.
function updateHeadline() {
  if (ingredients.length === 0) {
    heroTitle.textContent = DEFAULT_TITLE;
    heroTitle.classList.remove("is-long");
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
      item.append(document.createTextNode(part.text));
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

      feedback.textContent = ingredient.priority
        ? `${ingredient.name} marked as use first.`
        : `${ingredient.name} is no longer marked as use first.`;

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

      feedback.textContent = `${ingredient.name} removed.`;
      input.focus();
    });

    chip.append(nameButton, removeButton);
    list.append(chip);
  });
}

form.addEventListener("submit", (event) => {
  event.preventDefault();

  const name = input.value.trim().replace(/\s+/g, " ");

  if (!name) {
    feedback.textContent = "Type an ingredient, then press Add.";
    input.focus();
    return;
  }

  const alreadyAdded = ingredients.some(
    (ingredient) => normalize(ingredient.name) === normalize(name)
  );

  if (alreadyAdded) {
    feedback.textContent = `${name} is already on your list.`;
    input.focus();
    return;
  }

  ingredients.push({
    name,
    priority: false
  });

  input.value = "";
  renderIngredients();

  feedback.textContent = `${name} added.`;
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

function renderRecipes(recipes) {
  recipeList.replaceChildren();

  recipes.forEach((recipe) => {
    const card = element("article", "recipe-card");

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
    feedback.textContent = "Add at least one ingredient to find recipes.";
    input.focus();
    return;
  }

  findRecipesButton.disabled = true;
  feedback.textContent = "Finding recipes…";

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
    feedback.textContent = data.message || "";

    if (data.recipes.length) {
      results.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  } catch (error) {
    console.error(error);
    renderRecipes([]);
    feedback.textContent =
      "Recipes can’t be loaded right now. Try again in a minute.";
  } finally {
    findRecipesButton.disabled = false;
  }
});

renderIngredients();
