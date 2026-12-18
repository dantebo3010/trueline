## What this changes

<!-- One or two sentences. If it changes a number the README quotes, say which. -->

## Checks

- [ ] `make test` passes (the command the README and CI use)
- [ ] `make acceptance` passes, which runs the README's commands in a fresh virtualenv
- [ ] `make demo-gate` still passes the corpus that did not move, and fails the one that did
- [ ] If a number in the README, CHANGELOG, `docs/` or `fixtures/expected.json` moved, it was re-measured on this machine and the new value is in this pull request
- [ ] If this touches the question generator, `fixtures/expected.json` and the demo transcript were regenerated

## Anything you could not check

<!-- A claim you could not reproduce, a machine you do not have, a model you could not download. Say so here rather than leaving it implied. -->
