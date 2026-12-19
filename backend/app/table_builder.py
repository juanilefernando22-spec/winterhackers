from __future__ import annotations

import math
from sqlalchemy.orm import Session

from .models import EventSection, TableCondition, VenueTable
from .seating_engine import sync_table_seats

RECEPTION_NAMES = [
    "Champagne Rose", "Ivory Pearl", "Blush Peony", "Golden Orchid",
    "Gardenia Suite", "Silk Jasmine", "Velvet Lily", "Moonlight Magnolia",
    "Crystal Iris", "Eternal Lotus", "Amber Blossom", "Serene Camellia",
    "Starlight Dahlia", "Opulent Tulip", "Royal Lavender", "Whispering Willow",
]

MARRIAGE_NAMES = [
    "Mandap Royal", "Sacred Marigold", "Saffron Lotus", "Golden Jasmine",
    "Heritage Rose", "Banyan Grove", "Silver Peony", "Temple Lily",
    "Vedic Orchid", "Blossom Pavilion", "Graceful Iris", "Celestial Dahlia",
]


def build_section_tables(
    db: Session,
    wedding_id: int,
    section: str,
    table_count: int,
    seats_per_table: int,
    wheelchair_spaces: int,
    emergency_tables: int,
    emergency_seats_per_table: int = 8,
) -> list[VenueTable]:
    prefix = "R" if section == EventSection.RECEPTION.value else "M"
    names = RECEPTION_NAMES if section == EventSection.RECEPTION.value else MARRIAGE_NAMES
    created: list[VenueTable] = []

    cols = max(3, min(4, math.ceil(math.sqrt(max(1, table_count)))))
    x_gap = 210
    y_gap = 155
    start_x = 135
    start_y = 135

    remaining_wc = wheelchair_spaces
    for i in range(1, table_count + 1):
        row = (i - 1) // cols
        col = (i - 1) % cols
        is_front_row = row == 0
        is_priority_zone = row == 0
        wc_here = 0
        if remaining_wc > 0 and (col == 0 or col == cols - 1 or row == 0):
            wc_here = min(2, remaining_wc)
            remaining_wc -= wc_here

        zone = (
            "Front Row VIP"
            if is_front_row
            else ("Entrance Accessible" if wc_here > 0 else ("Garden Wing" if col == cols - 1 else "Main Hall"))
        )
        t = VenueTable(
            wedding_id=wedding_id,
            event_section=section,
            table_number=i,
            table_code=f"{prefix}-T{i}",
            label=names[(i - 1) % len(names)],
            zone=zone,
            capacity=seats_per_table,
            wheelchair_slots=wc_here,
            is_front_row=is_front_row,
            is_priority_zone=is_priority_zone,
            is_accessible=wc_here > 0,
            is_emergency=False,
            is_active=True,
            condition=TableCondition.AVAILABLE.value,
            pos_x=float(start_x + col * x_gap),
            pos_y=float(start_y + row * y_gap),
            shape="RECT" if is_front_row and i == 1 else "ROUND",
        )
        db.add(t)
        db.flush()
        sync_table_seats(db, t)
        created.append(t)

    # Distribute any remaining wheelchair slots onto early tables
    idx = 0
    while remaining_wc > 0 and created:
        target = created[idx % len(created)]
        add = min(1, remaining_wc)
        target.wheelchair_slots += add
        target.is_accessible = True
        sync_table_seats(db, target)
        remaining_wc -= add
        idx += 1

    # Emergency overflow tables (start inactive until organiser approves!)
    em_y = float(start_y + (math.ceil(table_count / cols)) * y_gap + 10)
    for e in range(1, emergency_tables + 1):
        et = VenueTable(
            wedding_id=wedding_id,
            event_section=section,
            table_number=table_count + e,
            table_code=f"{prefix}-E{e}",
            label=f"Emergency Reserve {e}",
            zone="Emergency Wing",
            capacity=emergency_seats_per_table,
            wheelchair_slots=1 if e == 1 else 0,
            is_front_row=False,
            is_priority_zone=False,
            is_accessible=e == 1,
            is_emergency=True,
            is_active=False,
            condition=TableCondition.AVAILABLE.value,
            pos_x=float(start_x + (e - 1) * x_gap),
            pos_y=min(em_y, 550.0),
            shape="RECT",
        )
        db.add(et)
        db.flush()
        sync_table_seats(db, et)
        created.append(et)

    return created
