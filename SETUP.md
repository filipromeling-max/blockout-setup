# Setting BLOCKOUT up in a repository: instructions for an AI assistant

You are setting up BLOCKOUT in the person's repository: a drawing of what is implemented, links from each block to its code, and a check that says when the two no longer fit. Work in **their** repository, not in this one. You need Git and Python 3.9 or later, nothing else.

## 1. Get this kit

Clone it outside their repository, in a temporary folder. It is only needed during setup.

```bash
git clone --depth 1 https://github.com/filipromeling-max/blockout-setup.git <temporary-folder>/blockout-setup
```

Below, `<kit>` is `<temporary-folder>/blockout-setup/blockout`. Start a new branch in their repository.

## 2. Draw what is implemented

If `docs/architecture/current.blockout.json` already exists, keep it and correct it. The check in step 4 does not find missing connections, so do this by reading the code:

- For each block, search its code for the clients it creates and the addresses it calls. Compare that with the connectors on the block. Background jobs, sign-in, feature flags and live updates are easy to miss.
- For each service that the code or configuration uses, see whether it has a block.
- Edit the file as `<kit>/references/format.md` describes, keep the ids and positions, look at the picture (`blockout.py preview <drawing>`), and go to step 3.

If there is no drawing yet:

1. Read `<kit>/references/analysis.md` and find what really runs and connects. Draw what the code and configuration show, not what the README claims.
2. Write a spec outside their repository, as `<kit>/references/spec.md` describes. Start from the closest shape in `patterns.md`. Take each `type` from `components.md`. Leave out `col` and `row`: the script places everything.
   - 6 to 15 blocks: things that run or store, outside services, and kinds of users. Not classes or libraries.
   - Give blocks short, lasting ids, such as `web` or `orders-db`. Code links and features use them.
   - Say how on each connector (`HTTPS`, `publishes`, `reads`).
   - Put every doubt on a sticky note. Never invent a service.
3. Build it and **look at the picture**. Fix errors and layout remarks, and rebuild with `--force` until it reads well.

```bash
python3 <kit>/scripts/blockout.py build <spec.json> -o docs/architecture/current.blockout.json --preview
```

## 3. Add the rest

```bash
python3 <kit>/scripts/repo.py init
```

It adds the check, a rule in `AGENTS.md`, a guide for features and `docs/architecture/code-map.json`. It keeps the person's own files and is safe to run again.

## 4. Link the code

In `docs/architecture/code-map.json`:

- `blocks`: the folders or files behind each block, for example `"api": ["services/api/"]`. Use `[]` for people, vendors and anything else whose code is not in this repository.
- `ignore`: folders that need no block, such as examples or design files. Do not hide a real service here: draw it.
- `watch`: extra files that often mean a new connection, for example `src/clients/`. Dependency and infrastructure files already count.

Then run these until the check says that everything fits:

```bash
python3 .github/blockout/scripts/repo.py update
python3 .github/blockout/scripts/repo.py check
```

## 5. Hand over

Commit on the branch. Open a pull request if the person agrees. Tell them:

- what you drew, what you left out, and **every point you were unsure of**, as questions they can answer
- to look at the picture in `docs/architecture/`, because the check cannot tell whether the drawing is right
- to make **Architecture drawing** a required check in GitHub after merging (Settings, Rules, Rulesets). Without it, a failed check is only a warning. For a private repository this needs a paid GitHub plan
- to open the repository in BLOCKOUT: **Repo** in the top bar, then choose the folder (Chrome or Edge)

Do not create a target drawing or features unless they ask. `docs/features/README.md` explains how.
