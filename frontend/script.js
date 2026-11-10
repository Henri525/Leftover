const ingredients = [];

const form = document.querySelector("#ingredient-form");
const input = document.querySelector("#ingredient-input");
const list = document.querySelector("#ingredient-list");
const emptyState = document.querySelector("#empty-state");
const count = document.querySelector("#ingredient-count");
const feedback = document.querySelector("#feedback");
const findRecipesButton = document.querySelector("#find-recipes");

function normalize(value) {
  return value.trim().toLowerCase().replace(/\s+/g, " ");
}

function renderIngredients() {
  list.replaceChildren();

  count.textContent = `${ingredients.length} added`;
  emptyState.hidden = ingredients.length > 0;

  ingredients.forEach((ingredient, index) => {
    const chip = document.createElement("div");
    chip.className = "ingredient-chip";

    if (ingredient.priority) {
      chip.classList.add("is-priority");
    }

    const nameButton = document.createElement("button");
    nameButton.type = "button";
    nameButton.className = "ingredient-name";
    nameButton.textContent =
      `${ingredient.priority ? "● " : ""}${ingredient.name}`;

    nameButton.setAttribute(
      "aria-label",
      `Use ${ingredient.name} first`
    );

    nameButton.setAttribute(
      "aria-pressed",
      String(ingredient.priority)
    );

    nameButton.title = "Click to toggle priority";

    nameButton.addEventListener("click", () => {
      ingredient.priority = !ingredient.priority;

      feedback.textContent = ingredient.priority
        ? `${ingredient.name} marked as a priority.`
        : `Priority removed for ${ingredient.name}.`;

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
    feedback.textContent = "Please enter an ingredient.";
    input.focus();
    return;
  }

  const alreadyAdded = ingredients.some(
    (ingredient) => normalize(ingredient.name) === normalize(name)
  );

  if (alreadyAdded) {
    feedback.textContent = "That ingredient is already on your list.";
    input.focus();
    return;
  }

  ingredients.push({
    name,
    priority: false
  });

  input.value = "";
  renderIngredients();

  feedback.textContent = `${name} added to your fridge.`;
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
    body.append(element("h3", "recipe-title", recipe.title));

    const meta = [`${recipe.servings} serving${recipe.servings > 1 ? "s" : ""}`];
    if (recipe.appliances.length) meta.push(recipe.appliances.join(", "));
    if (recipe.flagged_count) meta.push(`uses ${recipe.flagged_count} priority item(s)`);
    body.append(element("p", "recipe-meta", meta.join(" · ")));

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
    feedback.textContent = "Add an ingredient first to get started.";
    input.focus();
    return;
  }

  findRecipesButton.disabled = true;
  feedback.textContent = "Looking for recipes…";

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
      "Recipes are not available right now. Please try again in a moment.";
  } finally {
    findRecipesButton.disabled = false;
  }
});

renderIngredients();
