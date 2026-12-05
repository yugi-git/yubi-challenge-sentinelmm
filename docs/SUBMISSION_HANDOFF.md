# Final submission handoff

The assignment requires public or reviewer-accessible GitHub repository, candidate full name, roll number, problem number/title and exact frozen SHA by Sunday 5:00 PM IST. The source PDF does not print a calendar date; if the coming Sunday is intended it is 6 December 2026. Confirm with the coordinator. No post-cutoff commits.

1. Open `SUBMISSION.md` and replace the identity and repository URL placeholders with verified details. The report must stay under 800 words.
2. Run `make run` and `make benchmark`. Review all code, evidence and AI audit. If measurements change, update the report and committed benchmark evidence accurately; do not claim Docker was tested unless you actually run it.
3. On a Docker-equipped system: `docker pull python:3.13.5-slim-bookworm`; `docker image inspect --format '{{index .RepoDigests 0}}' python:3.13.5-slim-bookworm`. Replace `FROM` with the actual returned image reference (including digest) to freeze the base image, then run the documented build+run command.
4. Create a GitHub repository named `yubi-challenge-sentinelmm` (public or grant designated reviewers access). From this folder:

```sh
git init -b main             # skip if already a Git repository
git add .
git commit -m "Complete SentinelMM Yubi Problem 3 submission"
git remote add origin https://github.com/YOUR_USERNAME/yubi-challenge-sentinelmm.git
git push -u origin main
git rev-parse HEAD
```

If a remote exists, inspect `git remote -v` first instead of adding another. Do not force-push. Verify reviewer accessibility and that the remote commit matches local `git rev-parse HEAD`.

**Commit hash circularity:** embedding the exact SHA of a commit in its own tracked `SUBMISSION.md` changes the content and hence the SHA. The report points to the external handoff; supply the actual frozen SHA in the submission message (and ask the coordinator whether a separate annotated tag/parent reference is acceptable for the report field). Do not insert a stale SHA and represent it as the current commit.

Send to the campus coordinator (replace all placeholders):

```
Candidate Full Name: [FULL NAME]
College Roll Number: [ROLL NUMBER]
Problem: 3 – Adversarial Market-Making Agent
GitHub Repository URL: [URL]
Frozen Target Git Commit SHA: [git rev-parse HEAD output]
```

The local prototype is not registered on the official tournament platform. Confirm the official interface, rules, credentials and scoring before attempting integration. The user is responsible for final submission; this package does not send an email, register, or push to GitHub.
