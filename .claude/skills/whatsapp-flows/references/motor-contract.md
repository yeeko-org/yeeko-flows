# Engine contract: WaForm out / nfm_reply in

Verified against the code. Files involved:

| Concern | File |
|---|---|
| Send the Flow (behavior) | `services/behavior/multiple_select.py` |
| Build the interactive message | `interface/whatsapp/response.py::wa_form_to_data` |
| Outgoing model | `services/response/models.py::WaFormMessage` |
| Parse the completion webhook | `interface/whatsapp/request.py::_create_wa_form_reply` |
| Incoming model | `services/request/message_model.py::WaFormReplyMessage` |
| Handle completion (write extra + advance) | `services/processor/wa_form_reply.py` |

## Outgoing — what the engine sends

`wa_form_to_data` produces an `interactive` message of `type: "flow"`:

```jsonc
{
  "flow_message_version": "3",
  "flow_token": "<BuiltReply uuid>",
  "flow_id": "<published flow id>",
  "flow_cta": "Seleccionar",          // truncated to 20 chars
  "flow_action": "navigate",
  "flow_action_payload": {
    "screen": "SELECT",                // must match the Flow JSON screen id
    "data": {                          // the per-message catalog
      "title": "…",                    // sent, not declared/bound -> ignored
      "label": "…",                    // -> CheckboxGroup / TextBody
      "options": [{"id": "…", "title": "…"}],
      "min": 0,                        // sent, not bound -> ignored client-side
      "flow_token": "<uuid>"           // echoed back on completion
    }
  }
}
```

Only `options`, `label` and `flow_token` are declared in
`assets/multiselect.flow.json` and therefore actually bind; `title`/`min`/`max` <!-- nopath: relative to the skill folder -->
are tolerated extra keys.

With `dependent_options` and `gateway_option` (the dependent-list Flow), `data`
also carries, always together:

```jsonc
      "hint": "…",                     // description of the main list
      "options_esp": [{"id": "…", "title": "…"}],   // the second list
      "label_esp": "…", "hint_esp": "…",
      "show_esp": false                // the second list starts hidden
```

and the gateway item inside `options` gains the two actions that flip it:

```json
{ "id": "<gateway>", "title": "…",
  "on-select-action":   { "name": "update_data", "payload": { "show_esp": true } },
  "on-unselect-action": { "name": "update_data", "payload": { "show_esp": false } } }
```

`_normalize_options` drops any action an option brings; only
`_attach_dependent` adds them, and only to the gateway. A `gateway_option`
that is not among the main options is an error and nothing is sent. Without
the dependent parameters the payload is exactly the single-list one.

## Incoming — what the Flow must return

On submit, Meta posts `interactive.type == "nfm_reply"`. The engine reads
`nfm_reply.response_json` and pulls two keys, plus a third when present
(`_create_wa_form_reply`):

```json
{ "flow_token": "<uuid>", "selection": ["id1", "id2"], "selection_esp": ["id9"] }
```

- `selection` → `WaFormReplyMessage.selected` (coerced to a list).
- `selection_esp` → `WaFormReplyMessage.selected_dependent`; `[]` when the key
  is missing, which is every single-list Flow.
- `flow_token` → correlates back to the `BuiltReply` created when sending.

So the terminal screen's `complete` action **must** return `selection` and
`flow_token`. The single-list Footer does exactly:

```json
"payload": { "selection": "${form.selection}", "flow_token": "${data.flow_token}" }
```

and the dependent-list Footer adds `"selection_esp": "${form.selection_esp}"`.

## Completion handling

`WaFormReplyProcessor.process`:
1. Look up `BuiltReply` by `flow_token` (must be `is_for_write=True`).
2. Read `params` (set when the form was sent): `extra`, `dest_piece_pk`,
   `min`, `max`, and `gateway_option` when there is a dependent list.
3. `_merged_selection` — with the gateway in `selection`: `selection` minus
   the gateway, then `selection_esp` without duplicates. Otherwise
   `selection` alone: a hidden list keeps its ticks and Meta still sends
   them, so they count only while the gateway is ticked. The gateway is
   never stored.
4. `_validate_count` on the merged list — non-blocking; only logs if out of
   range.
5. Write the merged list into the target JSON extra (`origin="payload"`); a
   resubmission overwrites it.
6. Advance to `dest_piece_pk` via `PieceProcessor`.

No separate confirmation step: writing the extra and advancing happen in one
shot (the form submit *is* the confirmation).
