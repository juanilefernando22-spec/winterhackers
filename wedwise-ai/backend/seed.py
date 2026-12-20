"""Idempotent realistic wedding demo seed for WedWise AI."""
from .auth import generate_qr_token, hash_password
from .db import get_db, init_db, log_audit, utc_now_iso
from .seating_ai import build_damage_reassignment_plan, run_ai_seating_allocation


def create_tables_for_wedding(
    conn,
    wedding_id: int,
    event_type: str,
    normal_count: int,
    seats_per_table: int,
    wheelchair_spaces: int,
    emergency_count: int = 0,
) -> None:
    now = utc_now_iso()
    prefix = "R" if event_type == "reception" else "M"
    cols = 4
    remaining_wc = max(0, int(wheelchair_spaces))
    priority_count = max(2, min(4, normal_count // 2))

    for idx in range(normal_count):
        col = idx % cols
        row = idx // cols
        is_priority = 1 if idx < priority_count else 0
        # Distribute wheelchair spaces to front/accessible tables (never exceed 2 per table)
        wc_here = 0
        if remaining_wc > 0 and (is_priority or row == 0 or col in (0, cols - 1)):
            wc_here = min(2, remaining_wc, max(1, seats_per_table // 4))
            remaining_wc -= wc_here
        row_label = "Front Row" if is_priority else ("Middle" if row < 2 else "Garden Wing")
        code = f"{prefix}-T{idx + 1}"
        conn.execute(
            """
            INSERT INTO tables_inventory (
                wedding_id, event_type, table_code, label, row_group,
                pos_x, pos_y, capacity, wheelchair_capacity,
                is_priority_zone, is_emergency, emergency_approved,
                condition_status, condition_note, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, 'Available', '', ?)
            """,
            (
                wedding_id,
                event_type,
                code,
                f"Table {idx + 1}" + (" · Royal Front" if is_priority else ""),
                row_label,
                col,
                row,
                seats_per_table,
                wc_here,
                is_priority,
                now,
            ),
        )

    # Put any leftover wheelchair spaces onto first accessible tables
    if remaining_wc > 0:
        first_tables = conn.execute(
            "SELECT id, capacity, wheelchair_capacity FROM tables_inventory WHERE wedding_id = ? AND event_type = ? ORDER BY is_priority_zone DESC, id ASC",
            (wedding_id, event_type),
        ).fetchall()
        for t in first_tables:
            if remaining_wc <= 0:
                break
            can_add = max(0, (t["capacity"] - 1) - t["wheelchair_capacity"])
            add = min(remaining_wc, can_add)
            if add > 0:
                conn.execute(
                    "UPDATE tables_inventory SET wheelchair_capacity = wheelchair_capacity + ? WHERE id = ?",
                    (add, t["id"]),
                )
                remaining_wc -= add

    # Emergency / overflow reserve tables (unapproved by default!)
    base_row = (normal_count + cols - 1) // cols
    for idx in range(emergency_count):
        code = f"{prefix}-E{idx + 1}"
        conn.execute(
            """
            INSERT INTO tables_inventory (
                wedding_id, event_type, table_code, label, row_group,
                pos_x, pos_y, capacity, wheelchair_capacity,
                is_priority_zone, is_emergency, emergency_approved,
                condition_status, condition_note, updated_at
            ) VALUES (?, ?, ?, ?, 'Emergency Reserve', ?, ?, ?, 0, 0, 1, 0, 'Available', 'Awaiting organiser approval', ?)
            """,
            (
                wedding_id,
                event_type,
                code,
                f"Emergency Table {idx + 1}",
                idx % cols,
                base_row + (idx // cols),
                seats_per_table,
                now,
            ),
        )


def seed_demo_data() -> None:
    init_db()
    now = utc_now_iso()
    with get_db() as conn:
        if conn.execute("SELECT 1 FROM organisers WHERE email = ?", ("meera@wedwise.ai",)).fetchone():
            return

        org_cur = conn.execute(
            """
            INSERT INTO organisers (full_name, email, phone, password_hash, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            ("Meera Krishnan", "meera@wedwise.ai", "+91 98400 77881", hash_password("Organiser@2026"), now),
        )
        org_id = org_cur.lastrowid

        w_cur = conn.execute(
            """
            INSERT INTO weddings (
                organiser_id, wedding_code, wedding_name, couple_names,
                wedding_date, marriage_time, marriage_venue,
                reception_date, reception_time, reception_venue,
                total_capacity, normal_tables_count, seats_per_table,
                wheelchair_spaces, emergency_tables_count, emergency_seats_count,
                marriage_tables_count, marriage_seats_per_table, marriage_wheelchair_spaces,
                gift_notes, created_at
            ) VALUES (?, 'WED-2026-A82K9', 'The Royal Ivory Celebration', 'Aarav & Kavya',
                      '2026-12-27', '09:30', 'Lotus Courtyard Mandapam, Taj Coromandel, Chennai',
                      '2026-12-27', '19:00', 'Grand Ballroom, The Leela Palace, Chennai',
                      80, 6, 8, 4, 2, 16, 6, 8, 4,
                      'Your blessings mean the world to us. If you wish to gift something, these optional ideas will help us build our new home.', ?)
            """,
            (org_id, now),
        )
        wid = w_cur.lastrowid

        create_tables_for_wedding(conn, wid, "reception", normal_count=6, seats_per_table=8, wheelchair_spaces=4, emergency_count=2)
        create_tables_for_wedding(conn, wid, "marriage", normal_count=6, seats_per_table=8, wheelchair_spaces=4, emergency_count=2)

        guest_pw = hash_password("Guest@2026")
        sample_guests = [
            ("WWG-2026-10001", "INV-101", "Rajesh & Sunita Malhotra", "9840100001", 4, 3, "Malhotra Family", "Together near stage", 1, 1, 1, "Mr. Rajesh Malhotra", "Needs wheelchair space & step-free ramp near front exit", "Vegetarian", 1, "Arrived"),
            ("WWG-2026-10002", "INV-102", "Dr. Kavita Subramanian", "9840100002", 2, 1, "Bride Elders", "Quiet front row table", 1, 1, 1, "Mrs. Shanthi (Grandmother)", "Close to accessible restroom", "Jain Vegetarian", 1, "Arrived"),
            ("WWG-2026-10003", "INV-103", "Vikramaditya Rao", "9840100003", 5, 4, "Rao Cousins", "Keep all cousins together", 0, 0, 0, "", "", "Non-Vegetarian", 1, "Registered"),
            ("WWG-2026-10004", "INV-104", "Ananya & Rohan Mehta", "9840100004", 3, 2, "Mehta Family", "Near bride's family", 0, 0, 0, "", "", "Vegetarian", 0, "Arrived"),
            ("WWG-2026-10005", "INV-105", "Pranav Deshmukh", "9840100005", 4, 3, "College Friends", "Same table as friends", 0, 0, 0, "", "", "Non-Vegetarian", 0, "Registered"),
            ("WWG-2026-10006", "INV-106", "Sneha Iyer", "9840100006", 2, 1, "College Friends", "Near dance floor", 0, 0, 0, "", "", "Vegan", 0, "Registered"),
            ("WWG-2026-10007", "INV-107", "Arjun & Divya Nair", "9840100007", 5, 4, "Nair Family", "Grouped together", 0, 0, 0, "", "", "Vegetarian", 0, "Registered"),
            ("WWG-2026-10008", "INV-108", "Karthik & Priya Venkat", "9840100008", 4, 3, "Office Team", "With design colleagues", 0, 0, 0, "", "", "Vegetarian", 0, "Registered"),
            ("WWG-2026-10009", "INV-109", "Harshvardhan Singh", "9840100009", 4, 3, "Groom Relatives", "Close to mandapam view", 0, 0, 0, "", "", "Non-Vegetarian", 1, "Registered"),
            ("WWG-2026-10010", "INV-110", "Neha & Siddharth Kapoor", "9840100010", 3, 2, "Kapoor Family", "Any comfortable table", 0, 0, 0, "", "", "Vegetarian", 0, "Registered"),
            ("WWG-2026-10011", "INV-111", "Maya Krishnan", "9840100011", 3, 2, "Bride Friends", "Near music corner", 0, 0, 0, "", "", "Vegetarian", 0, "Registered"),
            ("WWG-2026-10012", "INV-112", "Devansh Patel", "9840100012", 4, 3, "Patel Family", "Together please", 0, 0, 0, "", "", "Jain Vegetarian", 0, "Registered"),
        ]

        for reg_id, inv_id, name, phone, att, fam, grp, pref, hw, wc, ast, anames, anotes, food, prio, r_stat in sample_guests:
            conn.execute(
                """
                INSERT INTO guests (
                    wedding_id, registration_id, qr_token, invitation_id, full_name, phone, password_hash,
                    attending_count, family_count, group_name, family_seating_pref,
                    has_wheelchair, wheelchair_count, assistance_count,
                    accessible_guest_names, accessibility_notes, food_preference,
                    priority_seating, reception_status, reception_checked_in_at,
                    marriage_status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Registered', ?)
                """,
                (
                    wid, reg_id, generate_qr_token(), inv_id, name, phone, guest_pw,
                    att, fam, grp, pref, hw, wc, ast, anames, anotes, food,
                    prio, r_stat, (now if r_stat == "Arrived" else None), now,
                ),
            )

        # Allocate both Reception & Marriage seating independently
        run_ai_seating_allocation(conn, wid, "reception", preserve_existing=False)
        run_ai_seating_allocation(conn, wid, "marriage", preserve_existing=False)

        # Seed Gift Ideas (optional curated wishlist)
        gifts = [
            ("Espresso & Pour-Over Coffee Station", "Home Appliances", "A compact espresso maker or matte brass pour-over kettle for our morning ritual.", "https://www.amazon.in/s?k=espresso+maker"),
            ("Cast-Iron Dutch Oven & Cookware Set", "Kitchen Equipment", "Ivory or sage-green enamelled Dutch oven ideal for family dinners.", "https://www.amazon.in/s?k=cast+iron+dutch+oven"),
            ("Minimalist Teak Console / Accent Chair", "Furniture", "Warm natural wood furniture voucher to style our living room.", "https://www.pepperfry.com"),
            ("Champagne Gold Linen Bedding Voucher", "Gift Vouchers", "Flexible home-decor gift card so we can match our bedroom palette.", "https://www.nicobar.com"),
            ("Handcrafted Brass Urli & Ceramic Vases", "Home Decoration Items", "Subtle artisan centerpieces for festive evenings at home.", "https://www.fabindia.com"),
        ]
        for title, cat, desc, link in gifts:
            conn.execute(
                """
                INSERT INTO gift_preferences (wedding_id, title, category, description, optional_link, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (wid, title, cat, desc, link, now),
            )

        # Seed Marriage & Reception announcements
        conn.execute(
            """
            INSERT INTO announcements (wedding_id, event_type, title, body, created_at)
            VALUES (?, 'marriage', 'Muhurtham Seating Opens at 8:45 AM', 'Priority and wheelchair-assisted guests are invited to arrive via the East Lotus Gate for direct ramp access.', ?)
            """,
            (wid, now),
        )
        conn.execute(
            """
            INSERT INTO announcements (wedding_id, event_type, title, body, created_at)
            VALUES (?, 'reception', 'QR Code Check-In at Grand Ballroom', 'Please keep your downloaded WedWise AI QR code ready at the welcome desk for instant table guidance.', ?)
            """,
            (wid, now),
        )

        # Mark one Reception table (R-T5) as an active sample Damage Alert? Let's keep all clean by default
        # or add a non-blocking sample resolved history + keep organizer able to trigger live alerts in 1 click.
        log_audit(conn, wid, "organiser", "WEDDING_CREATED", "Initialised sample wedding WED-2026-A82K9 with Reception & Marriage plans", "both")


if __name__ == "__main__":
    seed_demo_data()
    print("WedWise AI sample wedding seeded.")
