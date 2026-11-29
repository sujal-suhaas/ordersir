# OrderSir visual design

OrderSir should look and feel like a restaurant floor plan connected to a kitchen ticket rail. White work surfaces sit on cool gray, with ink-dark navigation, soft mint selection, and color that identifies a state at a glance. The floor map is the signature visual. Give the recording control the same obvious place on every active table, and make a confirmed order read like a paper ticket from across the pass.

This specification covers the visual and interaction design for the [MVP](MVP.md). The screenshots are the visual sources. The dimensions, typefaces, motion and state behavior below are OrderSir design decisions.

## Frontend implementation skills

Load and apply these three skills when building or reviewing the OrderSir UI.

- `$frontend-design` guides the visual implementation. Use the reference images and this spec to shape the floor plan, kitchen tickets, typography, spacing and copy. Compare screenshots of the built views with the references.
- `$apple-design` guides interaction. Apply immediate press feedback, consistent movement between views, interruptible motion for draggable sheets, and reduced-motion alternatives.
- `$modern-web-guidance` guides web platform choices. Retrieve the relevant guides before coding, then check the built UI in Chrome with `agent-browser`. Record evidence for the rules you apply, such as layout stability, modal focus and reduced motion.

## What to borrow from each reference

| Reference | Visible patterns | OrderSir application |
| --- | --- | --- |
| [waiter-1.webp](../design-inspo/waiter-1.webp) | Three white mobile panels over dark frames. An overhead floor map uses rectangular tables, chair marks, neutral empty tables and a mint selected table with a check. Small location pills, a thin top progress line, left-aligned forms, ruled summary rows and a full-width dark bottom button tie the flow together. | Make the floor map the primary waiter view. Carry table identity into the guest-count form, recording and draft review. Use the dark bottom action for the current step and thin rules between review rows. |
| [chef-1.webp](../design-inspo/chef-1.webp) | Ink navigation rail, pale task list, white detail surface. A cobalt segment and edge marker indicate selection. The detail header combines a ring and named status, followed by aligned item, quantity and instruction columns. One orange action anchors the detail. Food photos and an illustrated stats tile provide secondary accents. | Use the rail and the queue-to-detail hierarchy. Make the status and item rows the focus of ticket detail. Adapt the orange emphasis to the Preparing change warning and acknowledgment. |
| [chef-2.webp](../design-inspo/chef-2.webp) | Orders sit in lightly tinted vertical status lanes with stronger headers and dense white tickets. Each repeats a thumbnail, title, quantity and action. A dark sidebar frames the board. | Use the lanes for New, Preparing and Ready, with Served in a history view. Keep tickets white against tinted lanes and show instructions in full. Move tickets with labeled status controls. |
| [dashboard-1.webp](../design-inspo/dashboard-1.webp) | White, generously rounded cards on cool gray. Black and white segmented filters, a floating black icon pill with a white active circle, and lavender, green and amber state accents. A highlighted schedule card and a thin “Now” rule show priority without adding another panel. | Use the active white circle in the waiter’s top-level dock. Borrow the card rhythm and subtle section rules. Use whole-surface color for the selected table and small chips for secondary status. |
| [dashboard-2.webp](../design-inspo/dashboard-2.webp) | A large teal lead metric, smaller white metric tiles, short labels above large values, date-range pills, teal capsule bars on pale tracks and an anchored chart tooltip. The black nav pill sits apart from the content. | Use a teal lead metric and a compact two-column rhythm in Admin. Keep range controls beside the data they filter. Use this chart treatment if reporting is added. |

## Color

Larger surfaces stay calm. Set important text in Ink and keep tinted lane colors to headers, soft lane fills and state chips. The observed reference colors below are representative pixel samples from the WebP files.

| Core token | Value | Use |
| --- | --- | --- |
| Ink | `#181B24` | Primary text, role rail, floating dock and primary buttons. Dark chrome follows the waiter CTA and both dashboards. Use white on Ink. |
| Canvas | `#F1F3F4` | Page background. Draws from the cool near-whites in the waiter and dashboard references. |
| Surface | `#FFFFFF` | Forms, sheets, ticket faces and metric cards. |
| Mint | `#97D8D0` | Selected floor-plan table, sampled from the waiter reference. Pair with `#183C3D` text, a check and a visible outline. |
| Teal | `#246366` | Lead Admin metric with white labels and values. This darkens the reference teal `#3C8F93`, which can be used for chart bars on white. |
| Cobalt | `#294CB7` | Focus ring, selected ticket edge and active links on light surfaces. Draws from the first chef reference’s `#3658CA`. |

Use `#515D68` for secondary text, `#DFE4E8` for separators and `#7A838F` where a control outline must be distinguishable from its background. On dark chrome, use a white focus ring with an offset. Keep table selection in mint and kitchen status in the palette below, so a selected table can also have an independent order state.

| State | Fill | Text | Shared treatment |
| --- | --- | --- | --- |
| New | `#E7F0FF` | `#2348A5` | Text label and ticket count in the kitchen lane header |
| Preparing | `#FFF0D7` | `#754004` | Amber label and clock icon, where helpful |
| Ready | `#E4F5EA` | `#1C5A3C` | Text label and check icon |
| Served or available | `#E9EDF0` | `#424D59` | Neutral fill with the specific state written out |
| Draft or sample | `#F0E9FA` | `#593780` | Label the draft and identify sample text at its source |
| Recording, blocked or cancelled | `#FCE8E8` | `#932C37` | Dot and timer for recording, icon and explanation for errors, explicit label for cancelled tickets |

Use the Preparing pair for a pending kitchen change, with a dedicated **Order changed** label and an **Acknowledge change** action. Spell out the old and new values. Mark removals with a strikethrough and a text label. Every state remains distinguishable in grayscale.

## Typography

The references use readable sans-serif interfaces, with most hierarchy coming from weight, size and spacing. Use **Instrument Sans** for Latin interface text and the wordmark. It gives the rounded layouts a human feel while keeping repeated order rows compact. Use **Noto Sans Devanagari**, **Noto Sans Telugu**, **Noto Sans Tamil** and **Noto Sans Kannada** for the corresponding scripts. Keep script fonts available locally for the judge build and apply the correct `lang` to localized UI and transcript runs where known. Fall back to Noto Sans and the system sans-serif stack.

| Role | Size / line height | Weight and treatment |
| --- | --- | --- |
| Login wordmark | 36–48 / 1.05 | 700, Latin tracking `-0.025em` |
| Page title and Admin lead value | 28–36 / 1.14 | 650–700, Latin tracking `-0.02em` |
| Section and sheet heading | 20–24 / 1.25 | 650 |
| Waiter body, forms and buttons | 16 / 1.5 | 400–500 for text, 650 for actions |
| Kitchen table and quantities | 22–26 / 1.2 | 700, align repeated numbers |
| Kitchen dishes and instructions | 18–20 / 1.4 | 600 for dishes, 450–500 for instructions |
| Meta and status labels | 13–14 / 1.4 | 500–650. Keep kitchen status and time at 14 or larger. |

Sizes are CSS px equivalents at the default text scale. Use rem-based sizing and allow rows to grow. Keep tracking neutral for body and Indic scripts. Use at least 1.5 line height for Indic text and check stacked marks in real strings. Use tabular numerals for counts, timers and metric columns when the font supports them. Use sentence case, left-align multi-line text and right-align comparable numeric values. Keep long-form copy under 70 characters per line where space allows.

## Layout and responsive behavior

Use a spacing scale of **4, 8, 12, 16, 24, 32 and 48**. Set 16 px phone gutters and 24–32 px on tablet and desktop. Use 10–12 px radii for fields and compact tiles, 16–20 px for cards and ticket detail, and 24–28 px for a large sheet. Reserve pill shapes for status chips, segmented controls, the dock and the primary mobile action. Surfaces in a stack use tone and spacing for separation, with a soft shadow reserved for floating controls, sheets and the selected ticket if needed.

| Surface | Composition |
| --- | --- |
| Login | Center a compact sign-in area on the cool canvas. Set the wordmark above the actual entry actions. Keep the three one-tap demo actions visible together and put normal sign-in below. Group service notices in a slim text row that can wrap. |
| Waiter on phone | Keep to one column, about 560 px maximum on larger screens. Start with **Tables**, then the schematic map and a compact legend. Use a two-column tile grid when a detailed map cannot fit. Inside a table, put its number, guest count and status at the top, then capture and review content. Use a dark bottom dock only on top-level screens with multiple destinations. In the active order flow, the same area becomes a single bottom action. Keep back or close at the top and honor safe-area insets. |
| Kitchen on landscape and desktop | Use the dark rail, a compact queue header with connection state, then three flexible lanes with counts. Target about 280 px minimum usable width per lane, excluding the rail and gutters. Open a selected ticket in a side panel from wide layouts and a full-width detail or sheet when lanes would become cramped. Below roughly 1024 px, use a status segment and one full-width list. Keep a phone view usable without horizontal page scrolling. |
| Admin on desktop and phone | Group actual seeded menu and table data in two work areas with a primary metric above. Use a restrained shared rail on desktop and a short labeled navigation pattern on phones. On desktop, arrange metric cards in a 2–4 column grid where content fits. Collapse to one column when labels wrap excessively. Use sortable or filterable tables only when controls are wired to real data. |

```text
Waiter table                 Kitchen board                    Admin
← Table 16 · 3 guests        Rail | Kitchen      Connected    Rail | Admin
Current orders / Transcript       | New | Preparing | Ready        | Lead metric
Review rows and any issues        | Tickets in each lane           | Menu data | Tables
[ Confirm and send ]              | Selected ticket → detail       | Detail or filter
```

## Components and visual assets

- **Floor-plan table.** Use simple overhead rectangles with optional seat marks and table numbers. Expose every table as a real button with a name such as “Table 16, occupied.” Show “Available” or “Occupied” in the tile or beside it. Give the selected tile a dark teal border and check, with a separate, offset cobalt focus ring. Only show location pills when several areas exist.
- **Recording and review.** Keep the same bottom action position as **Start recording** becomes **Stop recording**, with a visible red dot, elapsed timer and level meter while recording. Give **Use sample transcript**, **Type order** and **Upload audio** clear entry points as applicable. Use the waiter reference’s thin top progress rule only in a fixed sequence such as starting a session. Show the transcript above the draft, and flag uncertain words or unmatched dishes inline with a plain-language reason. Align dish name, quantity and edit affordance in one row. Place cooking instructions under the dish where they can wrap. Use **Confirm and send** and explain why it is disabled when issues remain. On success, show **Sent to kitchen** only after server confirmation.
- **Kitchen ticket.** Show table and quantity prominently, then item, full instructions and time. Keep the next status action at the foot of each ticket. In detail, use ruled dish rows and a named stage marker with optional text such as “2 of 4.” Keep a change callout visible until acknowledged, including after reload. New tickets, connection loss and errors have visible text. Offer a separate **Enable sound** control if audible alerts are implemented.
- **Metric and chart.** Use short labels above large values and keep related tiles in one group. Show a date or comparison period only when meaningful. Follow the second dashboard’s teal bars, faint tracks and rounded ends if reporting ships. Pair chart marks with axis labels and values, and make details available by focus and tap. Keep report visuals out of the MVP until the corresponding data exists.
- **Icons, illustration and decoration.** Use one rounded outline icon set at 20–24 px with a consistent stroke and accessible names for icon buttons. The table-and-chair schematic is the primary illustration. A small line drawing of a table or ticket can support an empty state beside the action that resolves it. Use real dish thumbnails only where they help users distinguish menu items. Keep essential ticket text independent of images. Leave device frames, mock status bars, backdrop gradients, orbital dots, giant watermark lettering and the chef reference’s promo illustration in the reference imagery.

## Motion and interaction

The references are stills. These motion timings are proposed for OrderSir, using Apple’s principles of immediate feedback, spatial continuity and interruptible interactions.

| Interaction | Behavior |
| --- | --- |
| Tap or press | Show a pressed fill or a slight scale down on pointer-down, with immediate keyboard feedback too. Return over about 100 ms. Activate on normal click or key activation, and let a cancelled press leave the state intact. |
| Select a table, status or view | Update its visible selection immediately. If an indicator travels, keep it within its control and settle in 120–160 ms. Move keyboard focus normally and keep the selected state available to assistive technology. |
| Open or close ticket detail | Open toward the selected ticket’s side on desktop, from the bottom action area for an action-triggered phone sheet, and dismiss along the same path. Use roughly 180–220 ms for a simple transform and fade. Use a near-critically damped, interruptible spring only if the sheet is draggable. Track the finger through the drag, carry release velocity into settling and provide a labeled close control. |
| Recording and processing | Respond instantly to mic interaction and show when capture actually starts. Use a live input meter while recording. Keep the timer at fixed width. After stopping, display the real processing state and keep the fallback action reachable. |
| New or changed kitchen ticket | Add or update it when the committed event arrives. Use a short 120–160 ms opacity or fill transition and keep an explicit change marker until acknowledged. Avoid moving the ticket currently being read out from under the operator. |

Use one translucent layer at most, on floating navigation or an action dock. Keep forms and tickets opaque. Provide a solid dock fallback when blur is unsupported and when reduced transparency or higher contrast is requested. For `prefers-reduced-motion`, remove springs, scaling, translation and meter motion. Use an instant state change or a brief opacity transition and keep the timer and recording label visible. Keep status feedback independent of animation and sound.

## Implementation review

- Test the waiter flow at 360 and 390 px, the kitchen in landscape around 1024 px and at 1280 px or wider, and Admin on both phone and desktop. Check with text zoom and long Hindi and Telugu strings. Preserve wrapped instructions, visible action labels and safe-area spacing. Pad scroll content so the last item clears any fixed dock.
- Use at least **48 × 48 CSS px** touch targets and a visible keyboard focus ring. Give icon-only buttons accessible names. Keep ordinary text at **4.5:1** against its actual background and essential control boundaries and graphics at **3:1**. Recheck any tint or translucent treatment in context.
- Keep confirmations and transitions understandable by keyboard and screen reader. Restore focus when detail or a dialog closes. Announce order sent, order changed and errors without announcing every timer tick. Use labels and shape or icons alongside color.
- Walk through the real keyless flow with separate Waiter and Kitchen windows. Use the biryani sample, review it, confirm it, move it to Preparing and verify the replacement and acknowledgment. Check blocked mic, ambiguous draft and disconnected kitchen states. Apply the same layout and visual language when a provider is missing.
