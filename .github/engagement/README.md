# Public research traffic

[View the calendar and daily counts](https://github.com/Bidhan-ghimire/Bidhan-ghimire/tree/engagement) · [Run or inspect the workflow](https://github.com/Bidhan-ghimire/Bidhan-ghimire/actions/workflows/engagement.yml)

The workflow runs at 07:37 UTC. It reads public project metadata, clones and views, then writes the generated images and daily counts to the `engagement` branch of this profile repository. The project READMEs contain ordinary Markdown links. Daily updates leave those READMEs alone.

The dashboard header, project rows and clone and view badges sum all saved UTC days. Each project starts on its first recorded day. The heatmap shows the last 14 complete days of clones. Unique cloners and visitors use GitHub's separate 14-day report and appear in an expandable table.

## Access

1. [Create a fine-grained token](https://github.com/settings/personal-access-tokens/new) for the repositories in [projects.json](projects.json). Under **Only select repositories**, choose the listed projects. Set **Administration** to **Read-only**. GitHub includes access to repository metadata automatically.
2. Save the token as [TRAFFIC_TOKEN in the profile repository](https://github.com/Bidhan-ghimire/Bidhan-ghimire/settings/secrets/actions/new). Keep it out of source files, issues, logs and other repositories.
3. Run **Research project traffic** on `main`. The workflow uses GitHub’s temporary repository token to publish the results. Check the workflow log if a project is marked as delayed. Renew the read token before it expires.

The original BreedAPI clone badge and history still use their own workflow and existing secret. The companion badges use this profile repository.

## I used this research

Each badge links to its project's comment on [the profile issue](https://github.com/Bidhan-ghimire/Bidhan-ghimire/issues/1). GitHub's built-in workflow token reads the [reactions on each comment](https://docs.github.com/en/rest/reactions/reactions#list-reactions-for-an-issue-comment). The traffic secret needs no extra permissions.

Each daily refresh counts current 👍 reactions by account ID. The project badge counts distinct accounts on that comment. The profile badge counts the union across all projects. Removing a reaction removes its contribution at the next refresh. The script skips the owner, accounts GitHub identifies as bots, logins ending in `[bot]` and unavailable accounts. A user account can still be automated.

Reactions are public on GitHub. The workflow saves only counts and a UTC date in `engagement:reported-use.json`. If one reaction list fails, the workflow retains the previous complete snapshot and flags the delay. Check that the linked comment still exists and its ID is correct.

## Add a public project

1. Add the repository to the token’s selection. Check that its traffic is suitable for public display. Published history remains available in Git even after removing a project.
2. Add its exact repository name, short title, numeric ID and UTC creation date to [projects.json](projects.json). You can look up the ID and date with `gh api repos/Bidhan-ghimire/REPO --jq '{id,created_at}'`.
3. Add a comment for the project to the profile issue and link it from the issue's index. Save the number after `#issuecomment-` in the link as the project's numeric `comment_id` in `projects.json`.
4. Run the workflow and check the output before adding the image links below. Replace each `REPO` with the exact name and `COMMENT_ID` with the number from the comment link. An optional image, `visitors.svg`, is available for unique visitors.

```md
[![GitHub clones since tracking began](https://raw.githubusercontent.com/Bidhan-ghimire/Bidhan-ghimire/engagement/REPO/clones.svg)](https://github.com/Bidhan-ghimire/Bidhan-ghimire/tree/engagement/REPO)
[![Unique cloners over 14 days](https://raw.githubusercontent.com/Bidhan-ghimire/Bidhan-ghimire/engagement/REPO/cloners.svg)](https://github.com/Bidhan-ghimire/Bidhan-ghimire/tree/engagement/REPO)
[![Repository views since tracking began](https://raw.githubusercontent.com/Bidhan-ghimire/Bidhan-ghimire/engagement/REPO/views.svg)](https://github.com/Bidhan-ghimire/Bidhan-ghimire/tree/engagement/REPO)
[![I used this research](https://raw.githubusercontent.com/Bidhan-ghimire/Bidhan-ghimire/engagement/REPO/used.svg)](https://github.com/Bidhan-ghimire/Bidhan-ghimire/issues/1#issuecomment-COMMENT_ID "Add a public thumbs-up reaction to this project's comment")
```

## Check the numbers offline

From the profile repository root, use Python 3.11 or later. Both commands work without a token or network access.

```sh
python -B -m unittest discover -s .github/engagement
python -B .github/engagement/metrics.py --out preview
```

The preview uses the original GitHub Insights snapshot taken on December 22, 2026. The first ten projects have traffic through December 21. ChickenAct was created on December 22. The live workflow always starts from the most recent `engagement:history.json`.

To include reported use in the preview, add `--reports path/to/reported-use.json` with a saved copy from the data branch. The original traffic snapshot predates the reaction counts.

[GitHub’s traffic API](https://docs.github.com/en/rest/metrics/traffic) covers a rolling 14-day window. The workflow replaces overlapping dates and preserves earlier data. A missing day makes the displayed count a lower bound. Unique counts come directly from GitHub per repository and window. Do not add them across repositories or days.
