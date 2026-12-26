"""Offline tests: saved HTML pages through the schema.org and text parsers."""

import pytest
import requests

from recipe_scraper import get_recipe_from_url
from recipe_scraper.fetchers.website import extract_text_from_html, fetch_website_recipe
from recipe_scraper.parsers.schema import extract_json_ld_recipe, schema_to_recipe

from .fixtures import load_html

PAGE_URL = "https://example.com/recipe"


@pytest.fixture
def serve(monkeypatch):
    """Make requests.get answer with a saved page, or with the given body and status."""

    def _serve(name=None, *, body="", status=200):
        response = requests.Response()
        response.status_code = status
        response.url = PAGE_URL
        response.encoding = "utf-8"
        response._content = (load_html(name) if name else body).encode("utf-8")
        monkeypatch.setattr(requests, "get", lambda url, **kwargs: response)

    return _serve


class TestSchemaPages:
    """Pages with a schema.org Recipe."""

    def test_single_recipe(self, serve):
        serve("single_recipe.html")
        recipe = fetch_website_recipe(PAGE_URL)

        assert recipe._source == "schema.org"
        assert recipe.title == "Skillet Cornbread"
        assert recipe.description == "Crisp at the edges and soft in the middle."
        assert recipe.servings == "8 slices"
        assert recipe.prep_time == "10 minutes"
        assert recipe.cook_time == "25 minutes"
        assert recipe.total_time == "35 minutes"
        assert recipe.tags == ["cornbread", "skillet", "quick", "Side Dish", "American"]
        assert recipe.ingredients == [
            "1 1/2 cups cornmeal",
            "1/2 cup all-purpose flour",
            "1 tbsp baking powder",
            "2 eggs",
            "1 1/4 cups buttermilk",
        ]
        assert recipe.instructions == [
            "Heat the oven to 220°C with the skillet inside.",
            "Whisk the dry ingredients, then stir in the eggs and buttermilk.",
            "Pour into the hot skillet and bake until golden.",
        ]

    def test_graph_with_sections(self, serve):
        serve("graph_sections.html")
        recipe = fetch_website_recipe(PAGE_URL)

        assert recipe._source == "schema.org"
        assert recipe.title == "Lemon Chickpea Bowls"
        assert recipe.servings == "4"
        assert recipe.cook_time == "1 hour 5 minutes"
        assert recipe.tags == ["chickpea", "meal prep"]
        assert recipe.instructions == [
            "Drain and dry the chickpeas.",
            "Roast until crisp.",
            "Whisk the tahini with the lemon juice.",
        ]

    def test_broken_json_ld_is_skipped(self, serve):
        serve("broken_json_ld.html")
        recipe = fetch_website_recipe(PAGE_URL)

        assert recipe._source == "schema.org"
        assert recipe.title == "Tomato Toast"
        assert recipe.servings == "2"
        assert recipe.instructions == ["Toast the bread. Rub it with the cut tomato."]

    @pytest.mark.xfail(strict=True, reason="Parser bug: '@type' given as a list isn't matched")
    def test_type_as_list(self):
        assert extract_json_ld_recipe(load_html("list_values.html")) is not None

    @pytest.mark.xfail(strict=True, reason="Parser bug: list categories are nested inside tags")
    def test_category_and_cuisine_as_lists(self):
        recipe = schema_to_recipe(
            {
                "name": "Oat Cookies",
                "recipeCategory": ["Dessert", "Snack"],
                "recipeCuisine": ["American"],
            }
        )
        assert recipe.tags == ["Dessert", "Snack", "American"]


class TestTextPages:
    """Pages where the recipe is only in the visible text."""

    def test_no_schema(self, serve):
        serve("no_schema.html")
        recipe = fetch_website_recipe(PAGE_URL)

        assert recipe._source == "regex"
        assert recipe.title == "Weeknight Lentil Soup"
        assert recipe.prep_time == "10 minutes"
        assert recipe.cook_time == "35 minutes"
        assert recipe.ingredients == [
            "1 cup red lentils",
            "1 onion, diced",
            "4 cups vegetable stock",
            "Salt to taste",
        ]
        # The last three steps are right; see the expected failure below for the first.
        assert recipe.instructions[-3:] == [
            "Soften the onion in a little oil.",
            "Add the lentils and stock, then simmer until soft.",
            "Blend half of the soup and season.",
        ]
        assert recipe.notes == "Keeps for four days in the fridge."

    @pytest.mark.xfail(strict=True, reason="Parser bug: servings runs on into the next line")
    def test_servings_stops_at_line_end(self, serve):
        serve("no_schema.html")
        assert fetch_website_recipe(PAGE_URL).servings == "Serves 4"

    @pytest.mark.xfail(strict=True, reason="Parser bug: a 'Cook time:' line is read as a step")
    def test_cook_time_is_not_a_step(self, serve):
        serve("no_schema.html")
        assert len(fetch_website_recipe(PAGE_URL).instructions) == 3

    def test_page_furniture_is_removed(self):
        text = extract_text_from_html(load_html("no_schema.html"))

        for noise in ("Example Pantry", "Soups", "Flatbread", "tracking", "margin"):
            assert noise not in text

    def test_json_ld_without_a_recipe(self, serve):
        assert extract_json_ld_recipe(load_html("article_only.html")) is None

        serve("article_only.html")
        recipe = fetch_website_recipe(PAGE_URL)

        assert recipe._source == "regex"
        assert recipe.title == "Quick Pickled Onions"
        assert recipe.ingredients == ["2 red onions", "1 cup vinegar"]
        assert recipe.instructions == [
            "Slice the onions thinly.",
            "Pour over the hot vinegar and leave to cool.",
        ]


class TestFetchWebsite:
    """The fetch step around the parsers."""

    def test_get_recipe_from_url_sets_source_url(self, serve):
        serve("single_recipe.html")
        recipe = get_recipe_from_url(PAGE_URL)

        assert recipe.title == "Skillet Cornbread"
        assert recipe.src_url == PAGE_URL

    def test_http_error(self, serve):
        serve(body="Not here", status=404)
        with pytest.raises(ValueError, match="Failed to fetch .*404"):
            fetch_website_recipe(PAGE_URL)

    def test_page_without_text(self, serve):
        serve(body="<html><body><script>app()</script></body></html>")
        with pytest.raises(ValueError, match="Could not extract any text"):
            fetch_website_recipe(PAGE_URL)
