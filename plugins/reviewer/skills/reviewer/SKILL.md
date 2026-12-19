---
name: reviewer
description: Strict review of a pull request or a paper change, one line per remark, no praise, read as an ML engineer and a statistician. Wraps Anthropic's code-review:code-review command where the host allows it. Works on any git host (GitHub, Azure DevOps, GitLab). Use when the user says review, revue, reviewer, or asks for a review to post on a pull request, merge request or issue.
---

# Reviewer

A review that agents do not soften. It wraps `code-review:code-review` (Anthropic, plugin `code-review`) for the code, then adds the lens and the format below.

## 1. Find what changed

- A pull or merge request, on any host: its title, description, open threads and diff. Fetch both branches and run `git diff <target>...<source>`, or use the host's CLI (see Host notes at the end).
- A paper or a report: the diff of its source, its review log if it has one, and the logbooks, results folder or scripts its README names as the source of the numbers.

## 2. Run the base review

For code on GitHub, run `/code-review:code-review <n>` and keep only its validated findings. Do not post its comment: its output is an input here. On another host that command cannot read the request: do the same base review on the diff yourself (bugs, regressions, repo conventions) and keep only what you verified.

## 3. Add the lens

Read every change as an ML engineer and as a statistician. Check:

- Variance: one seed or three? Is a gap claimed larger than the seed spread or the test-page noise?
- Intervals: is a confidence interval or paired bootstrap given where two systems are compared? Does it include 0?
- Leakage and reuse: test data in training, near duplicates, choices made after looking at test errors.
- Witness and baseline: is the comparison fair (same data, same decoding, same scoring flag)? Is the baseline the closest one?
- Denominators: what is counted (pages, items, characters), and does the claim use the same unit as the table?
- Claims against evidence: "fixes", "best on all", "out-of-domain", "outside the noise". Does a table say so?
- Provenance: does each number come from the project's logbook or a command that can be rerun?

Patterns that recur, whatever the project or the metric:

- Seeds: "N standard deviations" from three runs means nothing, give the range. A single run next to seeds is not comparable to their mean. Sampling at decode time adds variance that seeds do not cover.
- Intervals: resampling items when the set has few independent groups (documents, speakers, sessions) understates the variance; resample the groups or say so. An interval that touches 0 is not a gain, whatever the share of draws.
- Held-out is not out-of-domain: if the source (publisher, site, speaker, session) is in training, the set is in-domain.
- A sub-metric that moves is not a fix: name the metric that moved, the headline metric may not have.
- A reference reviewed from one model's output leans toward that model; an unreviewed reference (text layer, scraped text) carries its own errors.
- A ratio between two small error rates inflates a small gap: give the points next to the ratio.
- Denominators: corpus-level versus mean per item, rounding before computing a difference, items dropped or failed without a count.
- A logbook number may be rounded from a rate: recompute from the raw outputs when the claim hangs on it.

## 4. Verify before flagging

Open the source or recompute. A remark is either confirmed or marked `not verified`. Never flag from memory. A false alert costs the author more than a missed one.

## 5. Write the remarks

- One line per remark. About 25 words at most.
- Format: `path:line | remark`. Without a line: `path | remark`.
- State the fact and what to change. No "consider", no "maybe", no "nice", no thanks, no summary paragraph.
- No praise, even for good work. Agents flatter by default; do not.
- Only the problem and what to change. Never a status report: no "builds without errors", no "no errors", no commit hashes, no what-was-run, no PDF line numbers, no history of the change. A review is not a commit message.
- Nothing to report: post nothing, tell the user in the chat.
- Skip style, taste and anything unverified.
- No em dashes, no emoji, no attribution line.

## 6. Illustrate when a picture is shorter than the sentence

- Use an image when it says the remark faster than words: an interface before and after, a screen against its design, a plot of the numbers, a diagram of a flow.
- Before and after: same size and scale, before or design on the left, after or app on the right, each difference boxed in red (`magick in.png -fill none -stroke red -strokewidth 3 -draw "rectangle x0,y0 x1,y1" out.png`; side by side with `magick left.png right.png +append`). A difference kept on purpose stays boxed, with its reason in one legend line.
- Plot: built from the raw outputs by a script that can be rerun; axes with units, the spread (seeds, intervals) drawn, only the comparison the remark is about.
- Diagram: the fewest boxes and arrows, drawn only when the structure is the remark.
- One image per remark, a title of a few words, at most one legend line, no prose around it. Box only what is visible on both images (section 4 applies).
- A design link (XD, Figma) is client-rendered: a plain fetch returns an empty shell. Open it in the browser and capture the screen; capture the app with Playwright or the browser.

## 7. Show, then post

- Show the exact lines, and the images, in the chat first. Post only on a yes.
- Post through the host's CLI or API: one review with inline comments where the host has them, otherwise one thread per remark. Only lines inside the diff can be inline; put the others in the review body, one line each.
- Never block the merge (no `REQUEST_CHANGES`, no "needs work" vote) unless the user asks.
- The comment leaves from the user's account: no 🤖 prefix once they have approved the text.
- Replying to a colleague's comment: quote it, two sentences at most, nothing they did not raise.
- A comment on an issue is one line.

## Host notes

Detect the host from the remote or the link: `github.com`, `dev.azure.com` or `visualstudio.com`, a GitLab domain. Say which commands were tried.

- GitHub (tried): `gh pr view <n> --json title,body,files`, `gh pr diff <n>`. Review with inline comments: `gh api repos/<owner>/<repo>/pulls/<n>/reviews` with `event: COMMENT` and `comments[]` of `{path, line, side: "RIGHT", body}`. Images go on an orphan branch `pr-assets`; ask before pushing it.
- Azure DevOps (reading tried, posting not): `az devops invoke --area git --resource pullRequests` or `pullRequestThreads` with `--route-parameters project=<p> repositoryId=<repo> pullRequestId=<n> --api-version 7.1 --organization <org url>`. Images go up as PR attachments (route `.../pullRequests/{id}/attachments/{name}`) and are linked in the thread.
- GitLab (not tried): `glab mr view <n>`, `glab mr diff <n>`, discussions through `glab api projects/<id>/merge_requests/<n>/discussions`. Images: `POST /projects/<id>/uploads` returns the markdown to paste.
- Any other host: `git diff` for the reading, and hand the user the text to paste.
