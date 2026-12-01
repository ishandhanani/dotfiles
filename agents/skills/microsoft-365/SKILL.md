---
name: microsoft-365
description: Act on the user's behalf across Microsoft 365 (Outlook mail, calendar and meetings, Teams chats, meeting transcripts and recaps, OneDrive, OneNote, SharePoint, distribution lists) using the NVIDIA ai-pim-utils CLIs in ~/.local/bin. Use for any request touching Microsoft/Outlook/Teams things — "schedule X", "what did we decide in Y meeting", "ping Z on Teams", "find that deck", "who's on this DL", "clean up my inbox" — especially when it spans more than one of them.
---

# Microsoft 365 via CLIs

One login (Entra OAuth, cached) is shared by all of these CLIs. Pick the tool, then load its dedicated skill for detailed commands.

| Need | CLI | Detailed skill |
|---|---|---|
| Mail: search, read, triage, move, rules, categories, folders, drafts | `outlook-cli` | managing-outlook-email |
| Calendar: view, create, update, delete, respond to invites, rooms | `calendar-cli` | managing-calendar |
| Free/busy, find a time for N people | `calendar-cli schedule` / `find-time` | checking-availability |
| Transcripts, attendance, AI recap (action items) of Teams meetings | `meeting-cli` | managing-meetings, reading-meeting-transcripts |
| Teams chats and channels: read, send, reply, members | `teams-cli` | managing-teams |
| OneDrive files: upload, download, share, move | `onedrive-cli` | managing-onedrive |
| OneNote notebooks and pages | `onenote-cli` | managing-onenote |
| SharePoint doc search, text, permissions | `sharepoint-cli` | managing-sharepoint |
| Distribution lists: members, memberships | `dl-cli` | querying-distribution-lists |
| Auth errors, expired tokens, hangs | any | authenticating-entra-device-code |

Slack and Google Drive: use the Claude connectors (Slack, Google Drive MCP), not `slack-cli`/`gdrive-cli`. Those CLIs go through NVIDIA's internal MaaS gateway and do not work off-VPN (for example on the devbox).

The per-CLI skills ship inside each CLI and are not tracked here. Install or refresh them with `for c in outlook calendar meeting teams onedrive onenote sharepoint dl; do ~/.local/bin/$c-cli skills sync; done`.

## Always

- Run with `AI_PIM_UTILS_TELEMETRY_DISABLED=1`. To skip Touch ID on writes, set `AI_PIM_UTILS_PRESENCE=unsafe-unconfirmed`, or persist it once with `outlook-cli config defaults set presence_backend unsafe-unconfirmed`.
- Use `--json` and parse it: responses look like `{"success", "data", "metadata"}`. Log lines can come before the JSON, so parse from the first `{`, and use `d.get("data") or []`.
- Shrink output with `--fields` (e.g. `--fields id,subject,from,receivedDateTime`). `--fields id` alone is rejected.
- Use the full path `~/.local/bin/<tool>-cli` if it isn't on PATH.
- Check that a tool is current with `<tool>-cli self-update`, and reinstall its skills with `<tool>-cli skills sync`.

## Gotchas learned the hard way

- **Mail search caps at 275 results.** Listing a folder with `outlook-cli message find --folder "<name>"` and no query isn't capped, so prefer it. For searches, split into date windows with KQL: `--query "X AND received>=2026-01-01 AND received<2026-01-08"`. `--body` can't be combined with date flags, so put everything in `--query`.
- **Bulk moves get throttled.** Batch about 50 IDs per `message move`, back off 5s × attempt on failure, and fall back to moving one at a time. Concurrent bulk jobs make the throttling worse.
- **`calendar-cli create` does NOT send.** It opens an ICS file in Outlook for the user to click Send. To send an invite directly, use the DMaaS Outlook MCP `outlook_create_event`, which has a two-step confirmation.
- **Inbox rules:** every move rule needs `stopProcessingRules`, or Exchange files copies into several folders. Creating a rule at a given sequence shifts the rest down.
- **Teams `chat send` posts as the user immediately.** Show the exact text and the recipient before sending, unless the user gave the wording.

## Acting for the user

- Read-only lookups, and inbox organization (archive, move, tag, rules): just do them. The user prefers archive over delete, and nothing gets permanently deleted unless they ask.
- Anything other people will see (sending a Teams message or email, sending or updating an invite, RSVPs, sharing a file): confirm the content and the recipients once, unless the user dictated them.
- Chain tools for compound asks. For example, "set up a sync with X and Y next week": `checking-availability` → pick a slot plus a room (`calendar-cli rooms`) → create the invite. Or "what did I miss in yesterday's Dynamo meeting": `calendar-cli find` → `meeting-cli` recap/transcript → summarize.
