# Sharing Skill Scout and collecting feedback

> Turn repeated AI chat instructions into reusable `SKILL.md` drafts.

Answer an active question with a practical step the reader can use immediately. If an example matches their workflow, link to that specific skill and say you maintain Skill Scout. Check the community's sharing rules before replying. The examples are readable on GitHub, and the local demo uses fictional chats. [Example gallery](https://github.com/nadirshahbazov/skill-scout/tree/main/examples/skills) · [Demo walkthrough](https://github.com/nadirshahbazov/skill-scout/blob/main/docs/GETTING_STARTED.md)

## Replies to adapt

Replace the opening with advice specific to the conversation. Use the example link that supports that advice.

### Release notes

> Start with the approved list of shipped changes and write one line about what each change lets users do. Tie migration steps and version numbers to that list, and flag anything still uncertain. I maintain Skill Scout. Its fictional release demo shows how recurring changelog instructions can become an editable skill draft. [Read the release changelog skill](https://github.com/nadirshahbazov/skill-scout/blob/main/examples/skills/release-changelog-helper/SKILL.md)

### Repeated SQL reviews

> If every SQL review starts with the same questions, make those questions a checklist. Ask for the dialect and intended result, then check join cardinality, null handling, filters, and grouping. Cite the changed line for each finding and flag missing schema context. I maintain Skill Scout, and this example puts that workflow into a reusable skill file. [Read the SQL review skill](https://github.com/nadirshahbazov/skill-scout/blob/main/examples/skills/review-sql-change/SKILL.md)

### Requirements and acceptance criteria

> Write one observable outcome per requirement and cite the requirement ID or source passage beside it. Keep unknown thresholds, actors, and exceptions visible as open questions. I maintain Skill Scout, and this example shows how to turn that repeated instruction into a skill draft you can edit. [Read the acceptance criteria skill](https://github.com/nadirshahbazov/skill-scout/blob/main/examples/skills/draft-acceptance-criteria/SKILL.md)

### Writing a `SKILL.md`

> Give the skill a precise name and a description that explains when to use it. Then list the procedure and describe how to handle missing inputs. The changelog example shows a small skill with those pieces. I maintain Skill Scout, which finds similar instructions in selected chat files and lets you review the draft before downloading it. [Read the finished `SKILL.md`](https://github.com/nadirshahbazov/skill-scout/blob/main/examples/skills/release-changelog-helper/SKILL.md)

## Weekly check

Use GitHub's free **Insights → Traffic** view once a week. It is available with repository push access and shows a rolling 14 days in UTC. Sum the daily view and full-clone totals for the previous seven complete UTC days. Copy the top **Referring sites** and their counts with the dashboard's 14-day window. A person can appear on multiple days, so use GitHub's deduplicated unique counts for their stated window and label them with its dates. [Repository traffic](https://github.com/nadirshahbazov/skill-scout/graphs/traffic) · [GitHub traffic documentation](https://docs.github.com/en/repositories/viewing-activity-and-data-for-your-repository/viewing-traffic-to-a-repository)

Keep a small private tally with the date and these separate measures.

| Measure | What to record |
| --- | --- |
| GitHub traffic | Views and full clones for seven complete days. Record top referrers for the rolling 14 days and keep unique counts labeled with their own windows. |
| First use | Distinct people who self-report completing the fictional demo or successfully scanning their own chats. Record the two outcomes separately. |
| Draft reuse | Follow-up replies that confirm actual reuse, replies that report no reuse, and follow-ups still unanswered. |

Use traffic to see whether people are finding the repo and replies to learn where the workflow helped or failed. Keep a short note about recurring friction using generic examples. Ask for a sanitized description or a synthetic reproduction if someone reports a problem. Keep private chat excerpts and personal identifiers out of the tally. [Feedback issues](https://github.com/nadirshahbazov/skill-scout/issues) · [Privacy and security](https://github.com/nadirshahbazov/skill-scout/blob/main/docs/PRIVACY.md)

## Seven-day follow-up

When someone says they tried Skill Scout, ask if they would welcome one follow-up. If they agree, return to the same conversation seven days after their first use.

> Did you use the draft in another chat over the past week? If so, what instruction did it save you from repeating? If you didn't use it, what got in the way? A short description is enough. Please keep private chat text and files on your own device.

Count reuse when someone reports actually using the draft in a later chat or workflow. Log downloads and intent to try as context in a notes field. Mark unanswered follow-ups as pending.

Use reports of later use to choose the next example. Look for a repeatable
task, a clear procedure, and a fictional input a new visitor can try. Link
to the walkthrough you publish so the contributor can see the result.
