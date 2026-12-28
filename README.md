# Set up BLOCKOUT in your repository

Keep a drawing of your architecture next to your code, and get told when the two no longer fit. [BLOCKOUT](https://blockoutdraw.com) opens the drawing, the plan for where it is going, and the features in between.

![An example drawing of a small shop](example/docs/architecture/current.svg)

## Set it up with an AI assistant

Open your repository in Claude Code, Codex, Cursor or another coding assistant, and paste this:

```
Set up BLOCKOUT in this repository. Clone https://github.com/filipromeling-max/blockout-setup into a temporary folder and follow its SETUP.md.
```

It draws what is implemented, links each block to its code and prepares a pull request. You check that the drawing is right.

## Set it up by hand

You need Git and Python 3.9 or later.

1. Draw your architecture in [BLOCKOUT](https://blockoutdraw.com) and save the file in your repository as `docs/architecture/current.blockout.json`.
2. In your repository, run:
   ```bash
   git clone --depth 1 https://github.com/filipromeling-max/blockout-setup.git /tmp/blockout-setup
   python3 /tmp/blockout-setup/blockout/scripts/repo.py init
   ```
3. In `docs/architecture/code-map.json`, list the folders behind each block. Use `[]` when the code is not in your repository.
4. Run the two commands below, and open a pull request.
   ```bash
   python3 .github/blockout/scripts/repo.py update
   python3 .github/blockout/scripts/repo.py check
   ```

## What it adds

| File | What it is |
| --- | --- |
| `docs/architecture/current.blockout.json` | What is implemented |
| `docs/architecture/code-map.json` | The code behind each block |
| `docs/architecture/README.md` and `.svg` files | Pictures and links to read on GitHub, made from the drawing |
| `docs/features/README.md` | How to describe features that lead to a target drawing (optional) |
| `AGENTS.md`, `CLAUDE.md` | A rule that asks AI assistants to update the drawing in the same pull request. Your own text is kept |
| `.github/workflows/blockout.yml`, `.github/blockout/` | The check |

See the [example](example/docs/architecture/README.md).

## What the check does

It runs on every pull request, in your own GitHub Actions. It sends nothing anywhere. It fails when:

- a folder of code has no block, or linked code is gone
- a picture is older than its drawing
- dependencies or infrastructure files change, but the drawing does not. If the architecture is the same, write `Architecture: no change, <why>` in the pull request
- a feature is marked done, but its blocks are not in the current drawing

It cannot tell whether the drawing is right, and it does not notice a missing service, or a new connection made only in ordinary code. A person still has to look.

To stop a failed check from being merged, make **Architecture drawing** a required check: Settings, Rules, Rulesets. In a private repository this needs GitHub Pro, Team or Enterprise.

## See it in BLOCKOUT

In [BLOCKOUT](https://blockoutdraw.com) in Chrome or Edge, click **Repo** and choose your repository's folder. BLOCKOUT shows the drawings and features, and changes a feature's file only when you save it.

## Update or remove it

- **Update:** clone this repository again and run `repo.py init`. It replaces the files in `.github/blockout/` and its own section in `AGENTS.md`, and nothing else of yours.
- **Remove:** delete `.github/blockout/`, `.github/workflows/blockout.yml` and the section between the `blockout` marks in `AGENTS.md`. Your drawings stay.
