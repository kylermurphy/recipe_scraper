# When Instagram blocks a request

Instagram limits automated access, and may refuse a request even for a public post.
`recipe_scraper` doesn't try to get around this. It makes one attempt, then stops with a message
saying what happened and what you can do instead.

## What to do instead

In the order to try them:

1. **Use the recipe's own website.** Many posts link to one, and those pages usually give a better
   result:

   ```bash
   recipe-scraper "https://example.com/the-recipe"
   ```

2. **Copy the caption yourself.** Open the post in your browser, copy the caption into a text
   file, and parse that. This sends nothing to Instagram:

   ```python
   from pathlib import Path
   from recipe_scraper import get_recipe_from_caption

   caption = Path("caption.txt").read_text(encoding="utf-8")
   recipe = get_recipe_from_caption(caption, url="https://www.instagram.com/p/ABC123/")
   recipe.to_markdown("_recipes/")
   ```

3. **Wait, then try once more.** Leave at least 15 minutes. A block can last hours, and repeated
   attempts can extend it.

4. **Log in with your own account.** Some posts are only shown to logged-in users. Logging in
   isn't guaranteed to work, and Instagram may restrict an account it thinks is automated.

   ```bash
   recipe-scraper "https://www.instagram.com/p/ABC123/" --username <user> --password <pass>
   ```

   Accounts with two-factor login aren't supported. Don't put a password in source code; read it
   from an environment variable.

## Messages

Refusals raise `InstagramBlockedError`. It is a `ValueError`, so code that already catches
`ValueError` keeps working.

| Message starts with | Meaning | What to do |
| --- | --- | --- |
| `Instagram blocked the request (401 Unauthorized)` | Blocked or rate-limited | Wait, or copy the caption |
| `Instagram refused the request (403 Forbidden)` | Blocked | Wait, or copy the caption |
| `Instagram rate-limited the request (429 Too Many Requests)` | Too many requests | Wait, or copy the caption |
| `Instagram only shows post … to logged-in users` | Login wall | Log in, or copy the caption |
| `Instagram answered without the data for post …` | Usually a block | Wait, or copy the caption |
| `Instagram stopped the request and wants a login or security check` | Session ended or check required | Complete the check in your browser |
| `Instagram wants a security check for …` | Check required at login | Complete the check in your browser |
| `Instagram asked for a two-factor code for …` | Two-factor login is on | Copy the caption |
| `Instagram blocked the login page` | Blocked before login | Wait, or copy the caption |

These are plain `ValueError`s, because Instagram isn't blocking you:

| Message starts with | What to do |
| --- | --- |
| `Instagram post not found` | Check the URL; the post may be deleted or private |
| `Post … has no caption text` | There is no recipe text to read |
| `Invalid Instagram credentials` | Check the username and password |
| `Failed to log in to Instagram` | Read the reason after the colon |
| `Could not reach Instagram to log in`, `Instagram connection error` | Check your connection and try later |

## Handling it in code

```python
from recipe_scraper import InstagramBlockedError, get_recipe_from_url

try:
    recipe = get_recipe_from_url(url)
except InstagramBlockedError as exc:
    print(exc)  # stop here; don't loop and retry
```
