---
description: Lint the awesome list in this repository and check its links, then report what needs fixing
---

Check the awesome list in this repository and report its health.

1. Make sure the CLI is available: `opossum --version || pip install opossum-awesome`
2. Run `opossum lint`. Report errors and warnings separately — errors break the
   list, warnings are style.
3. Run `opossum fmt --check` and `opossum toc --check` to see whether the file
   needs formatting or a table of contents rebuild.
4. Run `opossum check --only-errors` to find dead links. This hits the network,
   so mention that it may take a while on a large list, and use
   `--section $ARGUMENTS` if a section was named.
5. Summarize: what is broken, what is style, and what you would fix. Apply the
   safe mechanical fixes (`opossum fmt`, `opossum toc`) if the user asked you to
   fix things; otherwise just report.

Do not hand-edit the markdown to fix anything opossum can fix itself.
