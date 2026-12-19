# Gallery & captures

The **Gallery** is the history of every saved burst. Use it to find a visit, compare the six photos, download an original, or confirm which bird was there.

Open it from the header: **Gallery**.

![CatCam Gallery showing burst cards with six photos and filter controls](images/gallery.png)

## Browsing bursts

Each card is one burst. The heading shows:

- The **date** and **time** of the burst.
- The **bird type** when one is known, or a result such as **Other animal**, **No bird detected**, **Pending classification**, **Classification error**, or **Unclassified**.
- How many **available photos** the burst still has.
- A detection note, such as **Google Vision bird classification**, **AIY estimate: Northern Cardinal · 82.0% confidence · Unreviewed**, or **✓ Confirmed species**.

Select any thumbnail to open that photo, or **Open burst →** to see the whole burst.

!!! note "Why are fewer than six photos shown?"
    Cleanup can remove photos from old non-bird bursts. A card only shows photos that are still available on disk.

Species are shown as the common name followed by the scientific name, for example **Tufted Titmouse (Baeolophus bicolor)**. This applies to bird type lists, AI estimates, and Discord alerts.

## Filters

| Filter | What it does |
| --- | --- |
| **Show** | **All bursts**, **Birds only**, **Needs review** (bird bursts without a confirmed species), **Other animals**, or **No birds**. **Other animals** lists bursts kept because a non-bird animal, such as a squirrel, was seen. **No birds** also lists bursts with a classification error. |
| **Bird type** | Limits results to one bird type. Broad types such as Cardinal include more specific types. |
| **From date / To date** | Limits results to a date range. |
| **From hour / To hour** | Limits results to a time of day in the configured timezone. Choose **both** hours or **neither**. |
| **Sort** | **Newest first** or **Oldest first**. |

Press **Apply filters** to reload the list. The status line shows `Showing X of Y matching bursts`.

Your applied filters are kept in the Gallery URL. When you open a burst or a specific photo, **← Gallery** and **← Back to gallery** return to the same filters; your browser's Back button does too. You can also bookmark or share the filtered Gallery URL. A direct visit to Gallery without filters still uses your default Gallery preference.

- More bursts load automatically as you scroll toward the bottom. **Show more captures** remains for retrying if loading fails.
- When you open a burst and come back, the Gallery returns to the same place in the list.
- If no bursts match, the page says **No matching captures with photos available.**

!!! tip "The starting filter"
    The Gallery opens with the **Default gallery filter** from [Settings](settings.md#gallery-preferences). The usual default is **Birds only**. Choose **All bursts** to see everything.

### Date and hour rules

- If you choose a **From hour**, you must also choose a **To hour**, and the other way around.
- If you set both dates, the end date must be on or after the start date.
- Hours use the timezone configured in Settings, not the timezone of your phone.

## Review species from the Gallery

Each burst card has its own species controls, so you do not need to open the burst.

- **✓ Correct** confirms the AI estimate with one press. It appears when there is an estimate you have not confirmed. A species that is new to your list is added to it.
- To choose another species, pick it from the list and press **Save**. Use **＋ Add new species…** if it is missing.
- **Remove confirmation** undoes your choice.

The card updates in place. Under **Needs review**, a burst you just confirmed stays on screen so you can correct it, and drops off the next time the list is loaded.

Confirming a bird species on a burst marked **No bird detected** or **Other animal** records it as a bird and protects it from cleanup.

**Squirrels:** choose a species from **Other animals (squirrels)**, such as **Eastern Gray Squirrel (Sciurus carolinensis)**, **Fox Squirrel**, **American Red Squirrel**, **Southern Flying Squirrel**, or **Eastern Chipmunk**. The burst is then marked **Other animal** with that species, not as a bird, so it does not appear in Bird Activity. This also fixes a squirrel that the detector mistook for a bird. **Remove confirmation** restores the detector's original result.

## Open a burst

Select **Open burst →** to see the capture detail page.

![Capture detail page showing six photos, burst detection summary, and species confirmation controls](images/event-detail.png)

The detail page shows:

- The **burst summary** — bird result, engine, and species status.
- All available photos in a grid, each with a short detection description.
- The **Manually confirm species** panel.
- Links back to the Gallery and Dashboard.

### View a photo full size

Select a photo to open the viewer.

- Use **‹** and **›** to move between photos.
- On a keyboard, use the **left** and **right arrow** keys.
- Press **Esc** or **✕ Close** to close the viewer. If you opened the photo from a thumbnail in the Gallery, you return to the Gallery; if you opened it on the burst page, you stay on the burst page.
- **Open original ↗** opens the full-resolution JPEG in a new tab. Use your browser's save command to keep a copy.

The viewer also shows the detection metadata for the selected photo, including any species estimate or confirmation.

## Confirm or correct a species

AI species predictions are **estimates**, not confirmed identifications. Confirming a species improves your records and protects the burst from automatic cleanup.

1. Open the burst.
2. In **Manually confirm species (bird or squirrel)**, choose the correct species from the list. It has two groups: **Birds** and **Other animals (squirrels)**.
3. Press **Confirm species**.
4. The page shows **✓ Species confirmed: …** and the burst summary updates.

If the AI suggestion is already selected, you still need to press **Confirm species** to record it.

### Remove a confirmation

If you confirmed the wrong bird, press **Remove confirmation**. The AI estimate is kept, but the event is no longer marked as manually confirmed.

### Add a species that is not listed

1. Press **+ Add new species**.
2. Enter the common English name.
3. Press **Save new species**.
4. Select the new species and press **Confirm species**.

!!! info "What confirmation changes"
    A manually confirmed bird is treated as a bird event, and a confirmed squirrel as an **Other animal** event. Neither is **eligible for automatic non-bird cleanup**. Confirmation does not create new photos or call Google Vision.

## What the result labels mean

| Label | Meaning |
| --- | --- |
| **Bird** | At least one photo was classified as containing a bird. |
| **Other animal** | No bird was found, but a likely animal (for example a squirrel) was. All six photos are kept and a Discord alert is sent. The photo with the best guess is marked, for example `Possible animal: bear`. CatCam does not know which animal it is, so the guess may be wrong. |
| **No bird detected** | All checked photos were classified as non-bird and non-animal. |
| **Pending classification** | The burst is saved but detection has not finished. |
| **Classification error** | The detection service could not complete. The event is kept and is not silently retried with another engine. It is listed under **All bursts** and **No birds**. |
| **Unclassified** | An older event with no stored classification result. |
| **AIY estimate** | A species guess from the Local AI service. Not confirmed. |
| **✓ Confirmed species** | A person reviewed the photos and confirmed the species. |

## Downloading photos

- Use **Open original ↗** in the photo viewer to open the full-resolution image.
- Then use your browser's **Save image** or **Download** command.
- The original is the full six-photo-resolution JPEG, not the thumbnail.

## Deleting and retention

There is no delete button in the Gallery. Cleanup runs automatically according to [Storage & cleanup](settings.md#storage-cleanup):

- Only fully classified, non-bird bursts are removed.
- Bird bursts, manually confirmed birds, and **Other animal** bursts are preserved.
- The retention period defaults to 24 hours.

If disk space is a concern, lower the retention period in Settings. If you want to keep more non-bird bursts, raise it or turn cleanup off.
