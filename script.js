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

findRecipesButton.addEventListener("click", () => {
  if (ingredients.length === 0) {
    feedback.textContent = "Add an ingredient first to get started.";
    input.focus();
    return;
  }

  feedback.textContent =
    "Your ingredients are ready. Recipe matching is coming soon.";
});

renderIngredients();
