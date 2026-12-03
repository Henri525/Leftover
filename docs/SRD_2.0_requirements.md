# Leftover: Software Requirements, version 2.0

Final wording of every functional and non-functional requirement, checked against the code on `main` at a83e843 (3 Dec 2026). It replaces the requirements in `docs/SRD.pdf` and the change list `docs/CHANGES_1.2.md`. The requirements are numbered anew; the old numbers and the reasons behind each line are in `docs/SRD_2.0_status.md`.

Scope additions: recipe options (style, time, diets, calories, wish) and nutrition per serving shown as an AI estimate. Nutrition or allergy advice stays out of scope.

## Functional requirements

| ID | Requirement |
| --- | --- |
| FR-1 | The system shall offer the selection of kitchen basics and appliances as the first step after the user opens Leftover. |
| FR-2 | The system shall let the user select which kitchen basics they have from a displayed list of oil, salt, sugar, pepper, flour, butter, vinegar, water, and dried herbs and spices, where a herb, root or chili counts as this basic only when the recipe names it dried, ground, as flakes or as powder, and oregano and marjoram always count. |
| FR-3 | The system shall let the user select which of stove, oven, microwave, pan, pot and blender they can use. |
| FR-4 | The system shall offer the entry of groceries after the selection of kitchen basics and appliances. |
| FR-5 | The system shall let the user type in each grocery they have at home. |
| FR-6 | The system shall let the user enter a quantity with each grocery. |
| FR-7 | The system shall let the user flag any entered grocery as about to expire. |
| FR-8 | The system shall refuse a grocery that is entered without a quantity. |
| FR-9 | The system shall let the user start the creation of recipes by pressing generate. |
| FR-10 | The system shall use the selected kitchen basics, the selected appliances, all groceries with quantities and units, the number of servings and the recipe options of FR-49 to FR-54 to create recipes when the user presses generate. |
| FR-11 | The system shall drop every recipe whose ingredient list, steps or title name a food that the user has not entered, apart from the selected kitchen basics. |
| FR-12 | The system shall drop every recipe that needs an appliance the user has not selected. |
| FR-13 | The system shall drop every recipe that contains none of the flagged groceries when at least one grocery is flagged. |
| FR-14 | The system shall show three recipes when three or more valid recipes remain. |
| FR-15 | The system shall show, for each recipe shown, its ingredients and amounts. |
| FR-16 | The system shall show, for each recipe shown, its steps. |
| FR-17 | The system shall show, for each recipe shown, the appliances it needs. |
| FR-18 | The system shall show only the valid recipes when fewer than three valid recipes remain. |
| FR-19 | The system shall tell the user when fewer than three valid recipes remain. |
| FR-20 | The system shall drop every recipe that needs more of an entered grocery than the quantity the user entered for it. |
| FR-21 | The system shall show recipes that contain more flagged groceries before recipes that contain fewer. |
| FR-22 | The system shall let the user choose the unit of each quantity from g, kg, ml, l and piece. |
| FR-23 | The system shall let the user choose the number of servings before pressing generate. |
| FR-24 | The system shall ask the Language Model for recipes written for the chosen number of servings and apply the quantity check of FR-20 to these amounts without scaling them. |
| FR-25 | The system shall ask the Language Model for three different dishes that fit the selected kitchen and the entered groceries, then ask for one recipe for each dish. |
| FR-26 | The system shall not drop a recipe because of the amount it needs of a selected kitchen basic. |
| FR-27 | The system shall refuse to generate recipes when no grocery has been entered. |
| FR-28 | The system shall let the user press generate with no kitchen basics selected or no appliances selected. |
| FR-29 | The system shall refuse a grocery whose quantity is not a number greater than 0. |
| FR-30 | The system shall name every refused grocery in one message to the user. |
| FR-31 | The system shall show a short notice when the Language Model is not available. |
| FR-32 | The system shall show "Nothing fits yet." with the reason when no recipe is left after the checks, and name up to three groceries that the closest dishes would also need when the Language Model named any. |
| FR-33 | The system shall state the reason in every message that refuses a grocery or refuses to generate recipes. |
| FR-34 | The system shall let the user change the quantity and unit of an entered grocery before pressing generate. |
| FR-35 | The system shall let the user remove an entered grocery before pressing generate. |
| FR-36 | The system shall let the user take the flag off a flagged grocery before pressing generate. |
| FR-37 | The system shall check the quantity of every entered grocery again when the user presses generate. |
| FR-38 | The system shall keep the entered data for the current visit after a refusal, a notice or the "Nothing fits yet." message of FR-32, so that the user can change it and press generate again. |
| FR-39 | The system shall refuse a grocery that is entered without a unit. |
| FR-40 | The system shall let the user choose a number of servings from 1 to 6. |
| FR-41 | The system shall use 1 serving when the user chooses no number of servings. |
| FR-42 | The system shall compare a recipe amount with the entered quantity after converting both to the same unit (kg to g, l to ml, 1 tsp as 5 ml, 1 tbsp as 15 ml, 1 cup as 240 ml, and 1 ml counted as 1 g), compare pieces only with pieces, and drop a recipe whose grocery stays in another kind of unit after at most one retry, naming that grocery and its unit in the message. |
| FR-43 | The system shall show the short notice of FR-31 when the Language Model answers with something that cannot be read as recipes. |
| FR-44 | The system shall remember the selected kitchen basics and appliances on the user’s own device and select them again at the user’s next visit. |
| FR-45 | The system shall show, for each recipe shown, a photo from a photo service (Pixabay) found by the recipe title and its main ingredients, loaded after the recipe is shown. |
| FR-46 | The system shall show a recipe without a photo, with a short reason, when no photo is found, the photo service fails, or no photo has arrived 30 seconds after the page requested it. |
| FR-47 | The system shall preselect all nine kitchen basics and the stove, oven, pan and pot at the user's first visit, until the user changes the selection. |
| FR-48 | The system shall offer up to six common groceries the user has not entered yet and, when the user picks one, fill in its name and unit so that only the quantity is left to enter. |
| FR-49 | The system shall let the user choose the recipe style "Easy weeknight" or "Gourmet", with "Easy weeknight" as default, and ask the Language Model for recipes in that style. |
| FR-50 | The system shall let the user ask for recipes that take at most 30 minutes and drop every recipe whose total time, as stated by the Language Model, is longer. |
| FR-51 | The system shall let the user choose any of vegan, vegetarian, gluten-free, dairy-free, keto and low-carb, and drop every recipe whose ingredients or steps break a chosen diet or, for keto and low-carb, that has more than 20 g or 35 g carbohydrates per serving as estimated by the Language Model. |
| FR-52 | The system shall let the user set a maximum of 100 to 3000 kcal per serving and drop every recipe whose calories per serving, as estimated by the Language Model, exceed it or are missing. |
| FR-53 | The system shall let the user add an optional wish of at most 300 characters, pass it to the Language Model, and apply all checks of FR-11 to FR-13 and FR-20 to the recipes unchanged. |
| FR-54 | The system shall let the user ask for three other recipes for the same input with "Try 3 other recipes", and drop every recipe that repeats one of the last ten titles shown. |
| FR-55 | The system shall drop every recipe that uses fewer than two of the entered groceries, or fewer than all of them when the user entered only one. |
| FR-56 | The system shall show, on each recipe, which entered groceries it uses and mark the flagged ones. |
| FR-57 | The system shall show, for each recipe, its total time, difficulty, a short description, tips, a chef's note and storage advice whenever the Language Model provides them. |
| FR-58 | The system shall show the calories, protein, fat and carbohydrates per serving as estimated by the Language Model, labelled "Nutrition per serving, estimated by the AI." |
| FR-59 | The system shall show for every photo its source and, when known, the photographer, with a link to the photo page. |
| FR-60 | The system shall drop every recipe that uses more per serving than 250 g of raw grains or pulses (500 g cooked), 300 g of meat or fish, or 4 eggs, after at most one retry, and say which grocery was too much. |
| FR-61 | The system shall write recipes and messages in English and drop every recipe whose title, description or steps contain German words, apart from the user's own grocery names. |
| FR-62 | The system shall read an amount typed together with the grocery name, before or after it (for example "3 eggs", "300 g spinach"), and take the unit from the typed text or else from the unit menu. |

## Non-functional requirements

| ID | Quality | Requirement | Verification |
| --- | --- | --- | --- |
| NFR-1 | Correctness | The system shall show only recipes whose ingredients are all entered groceries or selected basics and whose appliances are all selected appliances. | Run 20 different test inputs; compare every ingredient and appliance of every recipe shown with the input; the number of recipes with an ingredient or appliance outside the input must be 0. |
| NFR-2 | Completeness | The system shall show only recipes that contain at least one grocery the user flagged as about to expire when at least one grocery is flagged. | In the same 20 test inputs, flag between one and three groceries in each; the number of recipes shown that contain none of the flagged groceries must be 0. |
| NFR-3 | Privacy | The system shall send the entered basics, appliances, groceries, servings and recipe options only to the Language Model (Ollama) on the same computer as Leftover, send to the photo service (Pixabay) only words of the recipe title and up to two of the recipe's ingredient names, collect no login, account or photo data, and keep the remembered basics and appliances only on the user's own device; the browser loads each photo from Pixabay, which sees the user's IP address. | Open every page and count login, account and photo upload fields, which must be 0 each; in 20 test inputs, inspect every request to the Language Model and the photo service; 0 items outside these lists. |
| NFR-4 | Availability | The system shall show a short notice of at most 20 words instead of recipes when the Language Model is not available. | Block the connection to the Language Model and press generate 10 times; in 10 of 10 attempts the notice is shown, it has at most 20 words, and 0 recipes are shown. |
| NFR-5 | Response time | The system shall show the recipes within 60 seconds after the user presses generate in at least 95 percent of requests. | Press generate with 20 test inputs on the demo laptop (Apple Silicon, 16 GB, as the README requires) with qwen2.5:7b, after the page has loaded the model, and record the seconds from the press to the recipes being shown; at most 1 of the 20 may take longer than 60 seconds. |
| NFR-6 | Data retention | The system shall keep the entered groceries, the chosen servings, the recipe options and the recipes shown only for the current visit in the browser and not store them afterwards, except that the server keeps at most 500 photo searches with their search terms for at most 24 hours in memory and writes recipe titles and grocery names with amounts to the log of the running server. | Enter groceries, close the page, open Leftover again; 0 groceries and 0 recipes are shown and servings are back at 1; a search of the server log and photo cache for the grocery names finds only the two exceptions above. |
| NFR-7 | Capacity | The system shall accept at most 30 recipe requests and 60 photo requests per minute from one address and at most 6 recipe requests at the same time, and show "Leftover is busy" instead of recipes for a refused request. | Send 31 recipe requests in one minute from one address; the 31st gets HTTP 429 and the page shows the busy notice. |
