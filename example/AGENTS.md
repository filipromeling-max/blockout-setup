<!-- blockout:start -->
## Architecture drawings (BLOCKOUT)

`docs/architecture/current.blockout.json` shows what is implemented. `docs/architecture/target*.blockout.json` shows where it is going, and `docs/features/*.md` are the steps between them. Read the current drawing before you change how services connect.

- **When a change adds, removes, renames or reconnects a service**, update the current drawing in the same pull request. Keep every existing block id and position. `.github/blockout/references/format.md` explains the file, and `components.md` beside it lists the names for `type`.
- **When a service's code moves or a new folder appears**, update `docs/architecture/code-map.json`: `blocks` lists the folders or files behind each block, `[]` means its code is not in this repository, and `ignore` lists what needs no block.
- **When you start a feature**, set its `status` to `building` and `owner` to your name and today's date, commit only that, push it, and open a draft pull request right away. BLOCKOUT then shows that it is being built. Never take a feature that an open pull request already builds.
- **When you finish a feature**, set its `status` to `done` and copy the blocks and connectors it adds from the target drawing to the current one, with the same ids, in the same pull request.
- **After any of these**, run `python3 .github/blockout/scripts/repo.py update`, then `python3 .github/blockout/scripts/repo.py check --base origin/main`, and commit the results.
- **When dependencies or infrastructure files change but the architecture does not**, put one line in the pull request description or a commit message: `Architecture: no change, <why>`. Write it only after comparing the drawing with your change.
- Draw only what the code shows. Put doubts on a sticky note in the drawing.
<!-- blockout:end -->
