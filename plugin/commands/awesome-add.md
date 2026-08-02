---
description: Add an entry to this repository's awesome list, choosing the right section and writing a conventional description
---

Add `$ARGUMENTS` to the awesome list in this repository.

The argument is usually a URL, sometimes a URL plus a name or a hint about the
section. Work out the rest:

1. `opossum --version || pip install opossum-awesome`
2. `opossum section list` to see the sections and how many entries each holds.
3. Pick the section that fits. If none does, say so and propose a new one with
   `opossum section add` rather than forcing the entry somewhere wrong.
4. For a GitHub repository, prefer `opossum add <url> --fetch` so the name and
   description come from the repository itself. Otherwise write a one-line
   description that starts with a capital letter, ends with a period, and says
   what the thing is.
5. Show the change first with `-n` if the placement is a judgement call.
6. Run `opossum lint` afterwards and report the result.

If opossum rejects the URL as a duplicate, do not force it with
`--allow-duplicate` — tell the user where it is already listed and let them
decide.
