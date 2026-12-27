# Features

Each file here is one step from the current drawing to a target drawing. The Repo view in BLOCKOUT shows them beside the drawings.

```
---
id: short-name-that-never-changes
title: What people can do afterwards
status: idea
target: docs/architecture/target.blockout.json
adds: [ids of new blocks]
changes: [ids of blocks it changes]
depends: [ids of other features]
---
## Goal
## Context
## Acceptance checks
```

- `status` is `idea`, `ready`, `building`, `review`, `blocked`, `done` or `dropped`. In `review` it works and waits for a person. A person decides when a feature is ready, and when it is done.
- An agent takes a feature that is `ready` and whose `depends` are done. It claims it by creating the branch `feature/<id>` on GitHub first. If the branch exists, the feature is taken.
