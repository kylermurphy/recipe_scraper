# Saved HTML pages for the parser tests

Each file is a whole page, laid out the way recipe sites publish them. The recipes and site names
are made up, so no site's content is copied into this repo.

| File | What it covers |
| --- | --- |
| `single_recipe.html` | One top-level schema.org `Recipe`, with `HowToStep` instructions |
| `graph_sections.html` | `Recipe` inside `@graph`, with `HowToSection` instructions and a list yield |
| `broken_json_ld.html` | An invalid JSON-LD block and an empty one before the valid `Recipe` |
| `list_values.html` | A top-level array, `@type` as a list, and category/cuisine as lists |
| `no_schema.html` | No JSON-LD: the recipe is only in the visible text |
| `article_only.html` | JSON-LD that isn't a recipe, so the text parser takes over |

To add a page: save it here, load it with `load_html("name.html")` from `tests/fixtures.py`, and
assert the exact fields you expect.
