# Privacy and security

## What Skill Scout reads

When you start a scan, Skill Scout reads the selected files or pasted chat as
data. The parser uses user messages for matching. The built-in demo uses
fictional transcripts packaged with the app.

## What the browser server holds

The loopback server keeps a bounded report of counts, redacted excerpts,
suggested and edited drafts, and review decisions in memory. Source file bytes and full
messages are used to analyze the request. Clear the session when you finish
and close the server to end all running sessions. Exported files follow your
browser or CLI file handling.

Use examples that you have permission to process. Typical credential, email
and path patterns are redacted from scan evidence. Redaction is best effort.
Names and other sensitive details can remain. Review evidence and edited
drafts before copying or sharing them.

## How the app connects

Skill Scout processes chats and suggests skill drafts with deterministic rules
in the Python process. The server checks for approval of the saved version
before it exports a browser draft.
The browser connects to the local loopback server. Installing Python
dependencies can require network access. The scan, review and export
workflow requires zero model calls or API credentials.

The browser session uses an HTTP-only session cookie and a token on mutations.
The server checks trusted local hosts and request origins. Imported text is
displayed as text. It cannot issue tool commands or install a skill.

## Reporting issues

Describe the behavior with the version, operating system and a small
synthetic input. Use GitHub's private vulnerability report if the repository
offers it. For other reports, keep original transcripts and credentials out
of issue attachments.
