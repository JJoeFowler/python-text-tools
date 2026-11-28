---
title: A sample document
description: Front matter
  lines are never joined.
---

# A heading stays on its own line

This paragraph was hard-wrapped
at a fixed width, and its lines
should be joined into one.

A second paragraph stays separate
from the first.

- A list item that wraps
  onto a second line.
- Another item.
  1. A nested item that
     also wraps.

Text before a break\
stays broken with a backslash.

Text before two trailing spaces  
stays broken by default.

> A quoted paragraph that
> wraps across lines.
>
> > A nested quote that
> > also wraps.

```python
def keep_this() -> None:
    """Code is never joined."""
```

    indented code
    is never joined

| Column one | Column two |
| ---------- | ---------- |
| a          | b          |

Setext heading
==============

[reference]: https://example.com
[another]: https://example.org

<div>
HTML is left
alone.
</div>

***
