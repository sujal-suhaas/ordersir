# OrderSir pitch brief

Export a short PDF with selectable text. Keep each slide’s main points readable without its images. Use observed results with sample sizes where available and label estimates and targets clearly.

## 1. Problem and solution

New waiters can miss quantities, modifications and special instructions when they take several orders in a noisy restaurant. The kitchen gets incomplete tickets or misses late changes.

OrderSir turns a short spoken order into an editable, menu-matched draft. The waiter confirms it before the kitchen sees it. The kitchen receives later changes with a visible acknowledgment step. Show the biryani replacement and final quantities as text.

## 2. Who it is for

Start with independent small and medium Indian dine-in restaurants. Waiters take and check orders, kitchen staff act on live tickets, owners track service quality, and diners get the order they requested. A typical target restaurant may have **5–20 staff** and **dozens to hundreds of diners a day**. Those are estimates per location. Initial language work covers English, Hindi and Telugu, including tested mixed-language examples.

## 3. Dependencies and failure

| Dependency | What it does | If it costs too much or stops working |
| --- | --- | --- |
| Sarvam AI | Transcribes volunteer or, in a future pilot, consented customer speech | Use typed or sample transcripts and menu entry. |
| Google Gemini | Extracts structured order changes | Use deterministic menu rules and waiter correction. |
| Supabase Storage | Holds private recordings | Use local-volume storage for new clips. Previously uploaded clips depend on the original storage backend being reachable. |
| Docker and PostgreSQL | Run the app and persist tickets and history | Keep deployment portable and restaurant data in a persistent volume. |

Use Wispr Flow for voice prompting during the build if required by the organizer brief. The app’s restaurant speech-to-text provider is Sarvam. Describe any provider you actually used and which integrations you verified.

## 4. Launch and measurement

Start with team role-play. Run the same orders with paper and with OrderSir. Compare time to kitchen, incorrect or missing items, correction accuracy and new-waiter task completion. Include a few noisy or mixed-language scripts and report what the system missed.

After team validation, approach one nearby independent restaurant for a limited pilot. Start with one shift and a sample menu, train waiters and kitchen staff together, and agree on recording consent and clip retention before capturing customer audio. Expand to additional shifts and then nearby restaurants if fewer mistakes and manageable training time show up in the results. Track food waste in the pilot with the restaurant.
