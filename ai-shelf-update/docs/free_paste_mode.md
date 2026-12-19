# Free mode: copy and paste from the AI apps

No API keys or credit needed. You ask the questions in the normal apps (Claude, ChatGPT, Gemini, Perplexity), paste the answers into a sheet, and AI Shelf builds the dashboard from them. Free accounts work.

## 1. Create the sheets

```bash
python -m ai_shelf paste-sheet
```

This creates one file per app in the `paste/` folder: `claude.txt`, `chatgpt.txt`, `gemini.txt` and `perplexity.txt`. Each has the 7 UK questions.

Options:
- More markets: `python -m ai_shelf paste-sheet --markets UK,ES,MX` (or `--markets all` for all 56 questions)
- Fewer apps: `python -m ai_shelf paste-sheet --apps claude,chatgpt`
- Start again: add `--force` (this replaces sheets that already have answers)

## 2. Fill them in

For each file:

1. Open the app in your browser.
2. Start a **new chat for every question**. A temporary or incognito chat is best, so earlier conversations don't influence the answer.
3. Copy the question from the sheet exactly, ask it, and wait for the full answer.
4. Copy the **whole** answer and paste it on the empty lines under `>> Paste the answer below:`. If the app shows sources or links, paste those too.
5. Save the file (**Ctrl+S**, or **Cmd+S** on a Mac).

Don't edit the lines that start with `#####`; they tell the tool which question each answer belongs to. You can stop and come back any time: empty answers are skipped.

## 3. Build the dashboard

```bash
python -m ai_shelf import-paste
```

It shows how many answers it found in each file, then builds `output/dashboard.html`. Right-click it in Codespaces and choose **Download** to open it in your browser. Run it again whenever you add more answers.

## Tips for fair results

- **Same conditions for every app.** Signed in or not, new chat each time, no extra context.
- **Note your setup.** For example: "UK, signed-in free accounts, December 2026". Answers vary by location, account and time.
- **Repeat if you can.** Answers change between attempts. Asking the key questions twice gives a more reliable picture.
- **Small samples are directional.** 7 questions × 4 apps is a snapshot, not a statistic; say so when you share it.

The `paste/` files are excluded from git by default. Commit them only if you're happy to publish the copied answers.
