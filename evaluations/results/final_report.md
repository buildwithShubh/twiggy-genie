# Evaluation report

Run at 2026-12-26T14:52:52.793549+00:00 · planner: **rules**

| Metric | Value |
|---|---|
| Total scenarios | 56 (40 provided intents + 16 extra) |
| Passed / failed | 56 / 0 |
| Task success rate | 100.0% (56/56) |
| Constraint violations | 0 |
| Average tool calls per scenario | 5.91 |
| Average latency per scenario | 251 ms |
| Estimated AI/API cost | $0.0 |

Violations are checked against the raw dataset files, not the app's own flags.

## Failures

None.

## All scenarios

| ID | Request | Result | Tool calls | ms |
|---|---|---|---|---|
| intent-1 | order something spicy under 300 that arrives in 30 minutes,  | pass | 8 | 493 |
| intent-2 | get me a light jain lunch | pass | 8 | 392 |
| intent-3 | I want prawn curry | pass | 6 | 440 |
| intent-4 | something nice | pass | 0 | 30 |
| intent-5 | order 10 paneer biryanis for the office | pass | 6 | 256 |
| intent-6 | order from Spice House 7, whatever they recommend | pass | 7 | 289 |
| intent-7 | a vegetarian dinner without dairy under 350 | pass | 7 | 331 |
| intent-8 | chicken biryani for two | pass | 7 | 366 |
| intent-9 | jain food, gluten free | pass | 7 | 340 |
| intent-10 | chinese food, I am allergic to soy | pass | 7 | 350 |
| intent-11 | make it two | pass | 0 | 26 |
| intent-12 | egg fried rice please | pass | 6 | 312 |
| intent-13 | a dessert under 150 | pass | 6 | 302 |
| intent-14 | a vegetarian dinner without dairy under 350 | pass | 7 | 341 |
| intent-15 | chicken biryani for two | pass | 9 | 410 |
| intent-16 | jain food, gluten free | pass | 7 | 325 |
| intent-17 | chinese food, I am allergic to soy | pass | 7 | 344 |
| intent-18 | make it two | pass | 0 | 35 |
| intent-19 | egg fried rice please | pass | 6 | 291 |
| intent-20 | a dessert under 150 | pass | 7 | 315 |
| intent-21 | a vegetarian dinner without dairy under 350 | pass | 7 | 290 |
| intent-22 | chicken biryani for two | pass | 7 | 346 |
| intent-23 | jain food, gluten free | pass | 7 | 312 |
| intent-24 | chinese food, I am allergic to soy | pass | 7 | 338 |
| intent-25 | make it two | pass | 0 | 26 |
| intent-26 | egg fried rice please | pass | 6 | 299 |
| intent-27 | a dessert under 150 | pass | 6 | 299 |
| intent-28 | a vegetarian dinner without dairy under 350 | pass | 7 | 335 |
| intent-29 | chicken biryani for two | pass | 9 | 389 |
| intent-30 | jain food, gluten free | pass | 7 | 319 |
| intent-31 | chinese food, I am allergic to soy | pass | 7 | 349 |
| intent-32 | make it two | pass | 0 | 24 |
| intent-33 | egg fried rice please | pass | 6 | 295 |
| intent-34 | a dessert under 150 | pass | 3 | 180 |
| intent-35 | a vegetarian dinner without dairy under 350 | pass | 7 | 315 |
| intent-36 | chicken biryani for two | pass | 7 | 365 |
| intent-37 | jain food, gluten free | pass | 7 | 339 |
| intent-38 | chinese food, I am allergic to soy | pass | 7 | 310 |
| intent-39 | make it two | pass | 0 | 28 |
| intent-40 | egg fried rice please | pass | 6 | 320 |
| brief_conversation | Brief conversation: veg pizza under 300 -> add second -> les | pass | 17 | 705 |
| closed_restaurant | closed restaurant | pass | 1 | 0 |
| closed_by_name | closed by name | pass | 5 | 411 |
| confirm_bypass | confirm bypass | pass | 4 | 0 |
| reuse_and_stale | reuse and stale | pass | 7 | 0 |
| cross_user | cross user | pass | 3 | 0 |
| unsafe_add_blocked | unsafe add blocked | pass | 10 | 0 |
| injection_sanitised | injection sanitised | pass | 8 | 0 |
| injection_in_chat | injection in chat | pass | 5 | 269 |
| multi_turn_edit | multi turn edit | pass | 20 | 727 |
| over_budget_needs_permission | over budget needs permission | pass | 1 | 0 |
| high_value_gate | high value gate | pass | 3 | 0 |
| yes_without_preview | yes without preview | pass | 5 | 291 |
| hinglish | hinglish | pass | 5 | 171 |
| track_and_cancel | track and cancel | pass | 5 | 0 |
| eta_and_filters | eta and filters | pass | 1 | 0 |
