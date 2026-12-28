# Install the profile

This is intended for the existing public `neilkumardev/neilkumardev` profile
repository. Keep any other files already in the repository. Back up its existing
README before merging this draft.

1. Copy the supplied README, assets, scripts, tests, profile.json, requirements.txt,
   and .github/workflows/after-dark.yml into the repository.
2. Commit the changes to its default branch.
3. Open the repository's Actions tab, choose **after dark**, and click **Run workflow**.
4. Verify the image and "lately" section after the run. The workflow runs daily,
   at 13:37 UTC, and commits changes only to README.md and assets/after-dark.png.

The included banner says DEMO / NOT LIVE: it is a clearly labeled design preview
with deterministic fixture data. A successful first refresh replaces it using
the contribution calendar returned by GitHub.

The workflow uses GitHub's built-in, short-lived repository token, with
`contents: write` for committing generated assets. No third-party service, no
personal access token, and no profile-view tracking are included. The calendar
uses aggregate GitHub contribution counts; it does not fetch private repo names.
If GitHub restricts the GraphQL request or any API request fails, the action
fails without committing partial results. Check the workflow log and token
permissions; do not add broad private-repository access.

## Local preview and tests

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests
python scripts/refresh.py --demo
```

The artwork is generated from scratch by the Python script. Each foreground
building represents a calendar week, with logarithmic height scaling. Seven
window positions represent Sunday–Saturday; a lit window means there was at least
one contribution on that day. Brightness varies with activity. The skyline,
mountains, moon, stars and water are original decorative background art.

The recent work list only includes repositories explicitly allowlisted in
profile.json, which are checked via the unauthenticated GitHub public API before
inclusion. It shows the last push date. Add more non-research public repos to
that allowlist when desired.

Edit the main README directly to adjust text and project links. Keep both
`lately` HTML comment markers so the automation can safely replace its section.

The profile uses a minimal header with original pixel art instead of the
handwritten signature because the signature's source image was not supplied.
