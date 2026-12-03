# Git cheat sheet (for people who do not use Git every day)

You only need **four commands**. Do them in this order, every time you want to share work.

| Step | Command | What it does |
|---|---|---|
| 1. Get the latest | `git pull --rebase` | Downloads everyone else's work and puts yours on top |
| 2. Check what you changed | `git status` | Lists changed files (should be only in **your** folder) |
| 3. Save a snapshot | `git add work/NAME` (your folder only) then `git commit -m "NAME: what I did"` | Start the message with your group letter |
| 4. Share it | `git push -u origin work-NAME` | Uploads your snapshot |

## If something goes wrong

| Problem | Fix |
|---|---|
| `push` is rejected ("fetch first") | Run `git pull --rebase`, then `git push` again |
| A **conflict** appears | Stop. Do not guess. Tell your captain. (Conflicts are rare because each group has its own folder.) |
| You edited a file by mistake | `git restore path/to/file` brings back the saved version |
| You want to undo your last commit (not pushed yet) | `git reset --soft HEAD~1` |
| You are not sure what you changed | `git status` and `git diff` |
| Git is asking for a password | On GitHub use a **Personal Access Token**, or sign in through **GitHub Desktop** |

## Never do this
- ❌ `git push --force` (it can delete other people's work)
- ❌ Add data files, recordings, screenshots, transcripts or anything from UPS (the `.gitignore` blocks most of them; do not try to bypass it)
- ❌ Edit another group's folder
- ❌ Work for hours without committing. Commit small and often.

## No command line? Use the website
Open the file on GitHub → pencil icon → edit → **Commit changes**. Fine for text and docs, not for code that needs testing.

## GitHub Desktop (visual)
1. **Fetch origin / Pull** (top bar) before you start.
2. Edit your files.
3. Write a summary at the bottom left, click **Commit**.
4. Click **Push origin**.

## For the leader
- Add collaborators: repo → **Settings → Collaborators → Add people**.
- To give everyone a normal default branch: **Settings → Branches → Default branch**, switch it to `claude/gracious-cannon-6tw8np`, or create a `main` from it.
- Check progress without asking anyone: open the **Commits** page, or `git log --oneline -20`.
