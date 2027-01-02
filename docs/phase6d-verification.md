# Pastoral services

The source is the supplied fifth printing of the 2019 Book of Common Prayer, © Anglican Church in North America. These plans use the Anglican Standard Text where the directions return to the Eucharist. The special service is selected explicitly and never scheduled automatically.

| Service | Pages | What to verify |
| --- | --- | --- |
| Burial of the Dead | 247–266 | Choose the order of the Office and Committal. Try a child’s readings, an absent body, cremation, a delayed Committal and Communion. |
| Holy Matrimony | 199–214 | Compare the banns and Declaration of Intention with the wedding. Check consent, ring choices, register signing, Communion and authorized deacon options. |
| Holy Baptism | 161–173 | Plan for adults and children, change movement to the font and compare the delegated deacon’s service. Exceptional cases are referenced on p. 173. |
| Confirmation, Reception and Reaffirmation | 175–196 | Compare standalone and combined orders, a Reception without confirmations, and Renewal of Baptismal Vows. Check the Creed, intercessions and return to the Eucharist. |

Choose a date in Services, My Calendar or a parish workspace. When Baptism or Confirmation has no calendar appointments, choose the Collect and readings in the plan. The Great Vigil retains its own initiation settings.

## Participants

Plan editors can see saved participant fields and service history. Only active roles are included when names are explicitly enabled. Changing the group or editing a name resets that choice in the planner. Check names before enabling them on a service with an existing live link. Review the names in the selected edition before publishing a fixed version.

Templates and service copies omit structured participant names. Text entered manually in titles or local additions is independent of these fields. Review that text separately. This is a planning tool and does not maintain sacramental registers.

## Regression coverage

The pastoral tests cover date review, order, leader permissions, names, offline copies, audiences, Word and PDF downloads, fixed publication and local Planning Center payload generation. Run the normal pytest suite and the opt-in Chromium workflows in tests/browser_pastoral.py. The latter check 320, 390, 768 and 1280 pixel viewports. No external plan writes or live Scripture requests are required.
