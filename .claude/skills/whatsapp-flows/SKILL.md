---
name: whatsapp-flows
description: Publish and wire WhatsApp Flows ("FormWa") into the yeeko-chat-flow
  engine via the Meta Graph API. Use when adding a multiple-select (checkbox)
  question, publishing a Flow, getting a flow_id, debugging the multiple_select
  behavior / WaForm / nfm_reply, or anything about CheckboxGroup, flow_token, or
  data_action_payload in this engine.
metadata:
  rules: 2026-09-05
  type: operations
  reader: both
---

# whatsapp-flows

Operational guide to **publish a WhatsApp Flow on Meta** and **wire it** to the
`multiple_select` behavior in this engine. The design-time notation (when to use
a FormWa piece in a `.md` flow) lives in the `flow-builder` skill; this skill is
the ops + engine-wiring side.

## Key architectural decision (already baked into the engine)

The engine sends Flows with `flow_action: "navigate"` and passes the catalog
**inline** in `flow_action_payload.data` (see
`interface/whatsapp/response.py::wa_form_to_data`). So:

- **No `data_channel_uri` / hosted endpoint is needed.** One **static published
  Flow** serves every multiple-select question; the options travel per-message.
  This keeps hosting cost at zero — important for the CACEH ~15 MXN ceiling.
- Dynamic options are fine: they ride in the navigate payload, not a server.

## The published Flow

The concrete operational data of CACEH's published Flow (flow_id, WABA, account,
Meta's CheckboxGroup limits) is **not kept here** — it lives with the product,
in ~/dev/yeeko/bot_caceh/docs/reference/2026-08-18-whatsapp-flow-publicado.md.
Keeping it in one place avoids the two copies drifting apart.

What is generic and stays here: a **static published Flow** with a single
terminal screen `SELECT`. Two shapes exist in `assets/`:

- **Single list** (`multiselect.flow.json`; `multiselect_desc.flow.json` adds a
  `description` per option): one `CheckboxGroup` bound to `${data.options}`,
  Footer `complete` returns `{ selection, flow_token }`.
- **Dependent list** (`multiselect_dependent_list.flow.json`): a second
  `CheckboxGroup`, `selection_esp` on `${data.options_esp}`, whose `visible`
  and `required` are bound to `${data.show_esp}`. One option of the main list
  — the *gateway* — carries `update_data` actions that flip `show_esp`, so the
  second list appears below when it is ticked. Each group takes its question
  as `label` and an instruction as `description` (`label`/`hint`,
  `label_esp`/`hint_esp`). Footer returns `{ selection, selection_esp,
  flow_token }`.

> **Reuse:** a single Flow backs *any* question of its shape — pass different
> `options`/`body`/`extra` when wiring. You do not publish a new Flow per
> question; you publish one only when the *structure* changes.

### What Meta's validator and docs settle

Learned by creating drafts; do not re-test:

- **No membership operator.** No expression can ask «is option X among the
  selected». The only route is a per-option `on-select-action` /
  `on-unselect-action` of `update_data` (Flow JSON ≥ 6.0) that sets a boolean
  declared in the screen's data model; it works on options that arrive inline.
- **A terminal screen's Footer can only `complete`.** `If` with
  `then: navigate` / `else: complete` is rejected («Expected 'complete'»), so
  «second screen only if ticked» is impossible without an endpoint; the
  dependent list on the same screen is the way.
- **A `CheckboxGroup` needs a non-empty `label`** (≤ 30 chars); missing or `""`
  is rejected. It also accepts its own `description`, rendered in grey under
  the label — put the question in the label and the instruction there.
- **A hidden list keeps its ticks**: they arrive in the completion payload
  even when the gateway was unticked. The engine discards them (see the
  contract).
- Write `If` conditions without backticks.

## Publishing a Flow (script)

`scripts/publish_flow.py` does create-as-DRAFT → fetch `validation_errors` →
publish only if clean. It exits non-zero on validation errors *after* creating
the draft, so a rejected draft still exists and must be deleted. The token comes from one of two sources, never printed: `--pid`
reads `Account.token` from the DB the script's Django settings point at (so the
Account must exist there), and without `--pid` it reads the `WA_TOKEN` env var —
the way to publish from local when the token of the target account is not in
the local DB.

```bash
# Validate a draft (no publish), token from an Account row:
.venv/bin/python .claude/skills/whatsapp-flows/scripts/publish_flow.py \
  --json .claude/skills/whatsapp-flows/assets/multiselect_desc.flow.json \
  --name "Multiselect con descripción" --categories OTHER \
  --waba <WABA_ID> --pid <ACCOUNT_PID>

# Same, token from a local secret file instead of the DB:
WA_TOKEN="$(tr -d '\n\r ' < ~/.secrets/<token_file>)" \
  .venv/bin/python .claude/skills/whatsapp-flows/scripts/publish_flow.py \
  --json … --name … --waba <WABA_ID>

# Publish an already-validated draft:
… --flow-id <DRAFT_ID> --waba <WABA_ID> --pid <ACCOUNT_PID> --publish
```

`<WABA_ID>` is the WABA of the number that will send the Flow (see the gotcha
on WABAs below); the ids in use are in the bot_caceh reference above.
Categories must be from Meta's closed list (`OTHER`, `SURVEY`, …). To change a
published Flow, publish a new one and swap the id. Whether a published Flow
can be edited in place is **doubtful**: Meta's lifecycle guide says an edit
returns it to Draft, its Flows API status table says a published Flow cannot
be updated; untested here.

### Trying a draft before publishing

A draft is invisible to users and deletable; a published Flow is neither.
The script covers none of these three steps — use the Graph API directly,
passing the token through `-H @<(printf 'Authorization: Bearer %s\n' "$(…)")`
so it never lands in argv:

- **Interactive preview:** `GET /<FLOW_ID>?fields=preview.invalidate(false)`
  returns `preview.preview_url`; append
  `&interactive=true&flow_action=navigate&flow_action_payload=<url-encoded
  {"screen":"SELECT","data":{…}}>&debug=true`. It runs the real actions and
  logs the `complete` payload. The link needs no login and lives 30 days, so
  put no personal data in the payload.
- **Send to a phone:** the normal interactive `flow` message with
  `"mode": "draft"` in `action.parameters` (body as `wa_form_to_data` builds
  it). The phone must have written to the sender number in the last 24 hours;
  the form shows a «only for testing» banner. The completion reaches the
  production webhook, where an unknown `flow_token` is logged as «BuiltReply
  no encontrado» and nothing else happens.
- **Delete:** `DELETE /<FLOW_ID>` (drafts only).

The preview runs in a browser: behavior on a phone is only settled on a
phone.

### Checking the token can manage Flows

Publishing needs the scope **`whatsapp_business_management`** (sending only needs
`whatsapp_business_messaging`). Verify with `debug_token` — its
`granular_scopes[*].target_ids` also list the WABA ids the token can act on:

```
GET https://graph.facebook.com/v21.0/debug_token?input_token=TOKEN&access_token=TOKEN
```

Its `target_ids` must include the WABA you publish into; a token of another
business cannot create Flows there.

## Wiring a multiselect question into a flow

Two ends must agree. The engine contract (what `WaFormMessage` sends and what
`nfm_reply` must return) is in
**[references/motor-contract.md](references/motor-contract.md)**. Seed the piece
with `FlowSeeder.wa_form_step`, which deliberately omits the auto-advance
fragment: the piece must send the form and *wait*; `WaFormReplyProcessor` fires
`dest_piece_pk` when the `nfm_reply` arrives.

Short version — the `multiple_select` behavior needs these params:

| Param | Meaning |
|---|---|
| `flow_id` | the published Flow id (see bot_caceh reference above) |
| `body` | the message text; also the CheckboxGroup label when `label` is absent |
| `label` / `hint` | the list's label (≤ 30 chars) and its grey description; `hint` binds only in the dependent-list Flow |
| `dependent_options` | the second list; requires the dependent-list Flow and `gateway_option` |
| `dependent_label` / `dependent_hint` | label and description of the second list |
| `gateway_option` | id of the main option that reveals the second list; never stored |
| `extra` | name of the JSON extra to write the chosen ids into (as a list) |
| `dest_piece_pk` | piece to advance to after submit |
| `options` *or* `options_extra` | `[{id,title}]` list, inline or from an extra |
| `min` / `max` | server-side safety net only (see below) |

With a gateway, the extra receives one list: the main ids without the gateway,
then the dependent ids — and only the main ids when the gateway is not ticked.

## Gotchas

- **min/max are not enforced client-side.** The generic Flows use
  `required: true` (forces ≥1) because `min/max-selected-items` were taken to
  need *static integers*; Meta's components reference now lists them as
  dynamic (`${data.…}`), untested here. `WaFormReplyProcessor._validate_count` is a
  non-blocking server-side check that only logs if the count is out of range.
  If you need a hard client-side max, that needs a Flow variant.
- **Extra data keys are harmless.** The behavior also sends `title`/`max` in
  `data`; the Flow ignores keys it doesn't declare. Only `options`, `label` and
  `flow_token` are bound in the single-list Flows; the dependent-list Flow
  also binds `hint`, `options_esp`, `label_esp`, `hint_esp` and `show_esp`,
  and every key a Flow declares must travel.
- **The `*_esp` key names are fixed by the published JSON.** The engine maps
  them in `DEPENDENT_DATA_KEYS` (`multiple_select.py`); renaming one means
  publishing a new Flow.
- **Flows belong to a WABA.** A number of another WABA cannot open the Flow
  even though the id is valid. Moving the bot to another account means
  republishing the Flow in the new WABA and swapping the `flow_id` in two
  places: the constant in the seed code, and — in an already-seeded DB — the
  `Fragment.addl_params["flow_id"]` of the `order=0` fragment of the
  multiselect piece — in CACEH, `d_actividades` — (or reseed with the new
  code).
- **Treat published Flows as immutable.** Edit the asset, publish a *new*
  Flow and swap the `flow_id` in the wiring; the old one keeps serving the
  messages already sent.
- **`flow_token` correlation.** The behavior creates a `BuiltReply`; its uuid is
  the `flow_token`. The terminal screen must echo it back or the completion
  can't be matched to the conversation.
