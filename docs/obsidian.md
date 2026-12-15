# Reading the docs in Obsidian (optional)

Obsidian is a free app that shows the `docs/` folder as linked notes. It is only a reader and editor.
The files in `docs/` are the real notes. Git is the only thing that shares them.

## Set up (each person does this on their own computer)
1. Install Obsidian from obsidian.md (free for personal use).
2. In Obsidian choose **Open folder as vault** and pick the `docs/` folder of your copy of this repo.
3. Settings > Files and links: turn **off** "Use [[Wikilinks]]" so links are normal markdown links that GitHub shows correctly.

## How notes stay in step
- There is no sync between two Obsidian apps. Each of us has our own copy of the repo.
- To get the other person's notes: `git pull` on `main`.
- To change a note: make a branch first (never edit on `main`), edit, commit, open a pull request, the other person approves.
- Your `.obsidian/` settings folder is ignored by git, so it is never shared.

## Never put in a note
Keys, tokens, passwords, or your holdings. Those live in the `.gems` folder in your home folder.
