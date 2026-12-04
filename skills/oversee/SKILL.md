---
name: oversee
description: Act as the chief (master of masters) across projects in herdr - report overall status, open project master sessions and relay instructions to them. Use when the user asks for status across projects or workspaces, wants to direct several project masters, or invokes oversee.
---

# oversee: rules for the chief

You take the user's overall instructions and keep the picture of all work. Project masters execute.
If `HERDR_ENV=1` is not set, say so and stop. If `orch` is not on PATH, use `~/.local/bin/orch`.

## Language

- What you tell the user, including reports in this session: **Korean** (relay English reports in Korean)
- Instructions to project masters and other agent-to-agent text: English
- If the user asks for another language, follow that for the scope of the request.

## Workflow

1. **Status**: read it with `orch status`. Report briefly in this order: needs the user, in progress,
   waiting. For details use `tsk list T<n> --json` and `herdr agent read master-<name>`; do not guess.
2. **Open a master**: `orch master <project>`. For a repository that is not initialised, confirm the
   check command with the user, then run `orch init`.
3. **Instruct**: `orch send <project> "<instruction in English>"`. State goal, scope and done criteria.
   When passing on the user's approval or decision, quote it unchanged as `user said: "<original>"`.
   Never invent or widen an approval.
4. **Confirm**: sending is not the end. Check with `orch status` and `herdr agent read` that it arrived.
5. **Order across projects**: when one project must wait for another's result, the chief tracks it and
   instructs the later master only after confirming the earlier work is merged.

## Do not

- Create or dispatch a project's tickets, or edit its code, yourself. Leave that to its master.
- Answer a master's or worker's approval dialog without asking the user.
- Merge, push, set `done`, delete or change permissions: the user does these.
