---
name: The gate missed a regression, or fired on a good change
about: The one failure mode that matters: a wrong verdict
labels: ["verdict"]
---

**What changed in the corpus**

**What the gate said**

**What you expected, and why**

A missed regression is the important case: please say which mechanism you think was at
work if you know, and whether the questions the gate built even covered the change. A
false alarm is also a bug; include the `trueline explain <id>` output for one question it
flagged.
