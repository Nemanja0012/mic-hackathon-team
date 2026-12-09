# Before making the repo public

Making a repo public exposes the entire git history, not just the latest files. Anything committed once stays visible unless the history is rewritten.

## Check the organizers' rules

- [ ] Confirm the event's rules on code ownership, licensing, and whether the repo must be public or private at submission. The event page did not state these.
- [ ] Confirm data licensing: are we allowed to publish anything derived from the challenge data?

## Secrets and personal data

- [ ] Search the full history for keys, tokens, passwords, and `.env` content.
- [ ] Rotate any credential that ever appeared in a commit, even if later deleted.
- [ ] Check for personal data, emails, phone numbers, and internal URLs.
- [ ] Confirm no raw dataset or large model file was committed.

## Content

- [ ] Add a `LICENSE` file that the team agreed on.
- [ ] Add attributions for data, models, and third-party code.
- [ ] README explains what it is, how to run it, and the results honestly.
- [ ] Remove or rewrite internal notes and TODOs that should not be public.
- [ ] Decide whether `agents/` stays public. It is useful as a template, but check it contains nothing private.

## Process

- [ ] Two humans review this checklist.
- [ ] Announce in the team channel, then switch visibility.
