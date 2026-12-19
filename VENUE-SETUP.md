# Set up your reception
1. From a new browser, select **Explore the local demo** to open the workspace. If a wedding is already open, use **Set up another wedding**, or open `http://127.0.0.1:8000/?new`.
2. Choose **Number of tables** (1–100) and **Seats per table** (1–20). For example, 12 × 8 gives 96 seats. The capacity protects actual bookings, not just the display.
3. Select **Create my seating plan** to open an empty map. Add a booking, find an arrangement, then confirm it. The guest pass uses the same numbered map. If using an initial roster, paste it under **Start with a guest list** before creating a wedding.
4. Save or bookmark the organizer link. The chosen layout is stored with this wedding. Creating a new wedding does not overwrite an existing wedding or invalidate its guest links. The active layout cannot be resized once the wedding has been created.

Dots around each table represent its seats. Filled dots are occupied. Tables also display used/total seats; full tables turn green. Front, warm and wheelchair markers in the generated map are preset placeholders. Do not use them for a real venue until they have been checked against the physical floor; per-table controls are not part of this release.

The separate **Try the 400-guest demo** uses 42 × 10. The stock local preview is no-cost and does not require configuring Google, Firebase or WhatsApp. Live services and deployment have not been tested here.

`Placecard-history.bundle` is the preserved history from the sign-in release; the extracted `Placard` folder is the runnable venue update. If continuing from the history rather than the extracted folder, apply `Placard-venue.patch` to commit `dd7a7650497af96c782be17acb8dc93f19d39156`.
