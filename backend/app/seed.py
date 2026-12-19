from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session

from .auth import generate_registration_id, hash_password
from .models import (
    AccessibilityRequirement,
    Announcement,
    AttendanceLog,
    AttendanceStatus,
    EventSection,
    GiftPreference,
    Guest,
    Organiser,
    SeatingAuditLog,
    TableCondition,
    TableConditionReport,
    UserRole,
    WeddingEvent,
)
from .seating_engine import compute_damage_reassignment_plan, run_ai_seating_allocation
from .table_builder import build_section_tables
import json


DEMO_CODE = "WED-2026-A82K9"


def seed_demo_data(db: Session) -> None:
    if db.query(WeddingEvent).filter(WeddingEvent.organiser_code == DEMO_CODE).first():
        return

    organiser = Organiser(
        full_name="Elena Rostova",
        email="elena@wedwise.ai",
        phone="+91 98200 11223",
        password_hash=hash_password("Wedding2026!"),
        role=UserRole.ORGANISER.value,
    )
    db.add(organiser)
    db.flush()

    wedding = WeddingEvent(
        organiser_id=organiser.id,
        organiser_code=DEMO_CODE,
        wedding_name="Aarav & Meera's Royal Celebration",
        couple_names="Aarav Kapoor & Meera Deshmukh",
        wedding_date="2026-12-20",
        wedding_time="10:30 AM",
        reception_date="2026-12-21",
        reception_time="6:30 PM",
        reception_venue="The Grand Taj Pavilion Ballroom",
        reception_address="Apollo Bunder, Colaba, Mumbai 400001",
        reception_capacity=100,
        reception_tables_count=10,
        reception_seats_per_table=10,
        reception_wheelchair_spaces=6,
        reception_emergency_tables=2,
        reception_emergency_seats_per_table=8,
        marriage_venue="Ivory Courtyard Gardens, Palace Heritage",
        marriage_address="Malabar Hill, Mumbai 400006",
        marriage_capacity=100,
        marriage_tables_count=10,
        marriage_seats_per_table=10,
        marriage_wheelchair_spaces=6,
        marriage_emergency_tables=2,
        marriage_emergency_seats_per_table=8,
        theme_note="Ivory, Champagne Gold & Soft Blush Floral Elegance",
        gift_intro_note=(
            "Your warm presence and blessings are the greatest gift we could ever ask for. "
            "Should you wish to celebrate our new home with a token of love, these optional suggestions are close to our hearts."
        ),
    )
    db.add(wedding)
    db.flush()

    build_section_tables(
        db, wedding.id, EventSection.RECEPTION.value,
        table_count=10, seats_per_table=10, wheelchair_spaces=6, emergency_tables=2, emergency_seats_per_table=8,
    )
    build_section_tables(
        db, wedding.id, EventSection.MARRIAGE.value,
        table_count=10, seats_per_table=10, wheelchair_spaces=6, emergency_tables=2, emergency_seats_per_table=8,
    )

    now = datetime.now(timezone.utc)
    guest_specs = [
        # (name, inv_id, mobile, attendees, family_cnt, fam_group, priority, p_reason, wc_cnt, assist_cnt, wc_names, wc_notes, food, status, rec, mar, walk_in)
        ("Rajesh & Priya Kapoor", "INV-101", "9876543210", 6, 5, "Kapoor Family", True, "Groom's Parents", 1, 1, "Grandmother Savitri Kapoor", "Requires wide aisle & step-free entrance", "Vegetarian", "ARRIVED", True, True, False),
        ("Vikram & Sunita Deshmukh", "INV-102", "9876543211", 6, 5, "Deshmukh Family", True, "Bride's Parents", 0, 0, "", "", "Vegetarian", "ARRIVED", True, True, False),
        ("Arjun Kapoor & Family", "INV-103", "9876543212", 5, 4, "Kapoor Family", True, "Groom's Brother", 0, 0, "", "", "Non-Vegetarian", "ARRIVED", True, True, False),
        ("Ananya & Rohan Deshmukh", "INV-104", "9876543213", 5, 4, "Deshmukh Family", True, "Bride's Sister", 0, 0, "", "", "Jain Vegetarian", "EXPECTED", True, True, False),
        ("Dr. Arvind & Rekha Sharma", "INV-105", "9876543214", 6, 5, "Sharma Elders", True, "Honoured Elder Guests", 2, 2, "Dr. Arvind Sharma, Aunt Kamla", "Near accessible restroom & quiet acoustic zone", "Vegetarian", "EXPECTED", True, True, False),
        ("Justice Vikramaditya Rao", "INV-106", "9876543215", 4, 3, "VIP Dignitaries", True, "Family Mentor & VIP", 0, 0, "", "", "Vegan", "ARRIVED", True, True, False),
        ("Kavita & Siddharth Malhotra", "INV-107", "9876543216", 8, 7, "Malhotra Family", False, "", 0, 0, "", "", "Vegetarian", "ARRIVED", True, True, False),
        ("Nikhil & Pooja Nair", "INV-108", "9876543217", 7, 6, "Nair Cousins", False, "", 0, 0, "", "", "Non-Vegetarian", "EXPECTED", True, True, False),
        ("Devika & Kabir Verma", "INV-109", "9876543218", 8, 7, "College Friends", False, "", 0, 0, "", "", "Non-Vegetarian", "ARRIVED", True, False, False),
        ("Harshvardhan & Meenakshi Iyer", "INV-110", "9876543219", 6, 5, "Iyer Family", False, "", 0, 0, "", "", "Vegetarian", "EXPECTED", True, True, False),
        ("Zoya & Farhan Siddiqui", "INV-111", "9876543220", 6, 5, "Mumbai Friends", False, "", 0, 0, "", "", "Non-Vegetarian", "EXPECTED", True, False, False),
        ("Ritu & Sanjay Agarwal", "INV-112", "9876543221", 8, 7, "Agarwal Family", False, "", 0, 0, "", "", "Jain Vegetarian", "EXPECTED", True, True, False),
        ("Aditya & Tara Sen", "INV-113", "9876543222", 6, 5, "Architect Studio", False, "", 0, 0, "", "", "Vegan", "EXPECTED", True, True, False),
        ("Manoj & Asha Kulkarni", "INV-114", "9876543223", 8, 7, "Kulkarni Family", False, "", 0, 0, "", "", "Vegetarian", "EXPECTED", True, True, False),
        ("Ishaan & Rhea Chatterjee", "INV-115", "9876543224", 7, 6, "Chatterjee Group", False, "", 0, 0, "", "", "Non-Vegetarian", "EXPECTED", True, True, False),
        ("Suresh Mehta (Late Addition)", "INV-116", "9876543225", 6, 5, "Mehta Relatives", False, "", 0, 0, "", "", "Vegetarian", "EXPECTED", True, False, False),
        ("Neha & Karan Joshi (Walk-in)", "WLK-901", "9876543226", 4, 3, "Walk-In Friends", False, "", 0, 0, "", "", "Vegetarian", "WALK_IN", True, False, True),
    ]

    created_guests = []
    for idx, spec in enumerate(guest_specs):
        (name, inv, mob, cnt, fam_cnt, fam_grp, prio, p_reason, wc_cnt, assist, wc_names, wc_notes, food, status, rec, mar, walk_in) = spec
        g = Guest(
            wedding_id=wedding.id,
            registration_id=generate_registration_id(DEMO_CODE),
            invitation_id=inv,
            full_name=name,
            mobile_number=mob,
            email=f"{inv.lower()}@example.com",
            attendees_count=cnt,
            family_members_count=fam_cnt,
            family_group_name=fam_grp,
            attending_reception=rec,
            attending_marriage=mar,
            food_preference=food,
            seating_preference=f"Prefer sitting with {fam_grp}" if fam_grp else "",
            is_priority=prio,
            priority_reason=p_reason,
            attendance_status=status,
            checked_in_at=now - timedelta(minutes=15 + idx * 7) if status in ("ARRIVED", "WALK_IN") else None,
            actual_arrived_count=cnt if status in ("ARRIVED", "WALK_IN") else 0,
            marriage_attendance_status="ARRIVED" if (mar and idx < 4) else "EXPECTED",
            is_walk_in=walk_in,
            qr_token=secrets.token_urlsafe(24),
        )
        db.add(g)
        db.flush()
        db.add(
            AccessibilityRequirement(
                guest_id=g.id,
                requires_accessibility=wc_cnt > 0,
                wheelchair_users_count=wc_cnt,
                assistance_needed_count=assist,
                affected_guest_names=wc_names,
                additional_requirements=wc_notes,
            )
        )
        if status in ("ARRIVED", "WALK_IN"):
            db.add(
                AttendanceLog(
                    wedding_id=wedding.id,
                    guest_id=g.id,
                    event_section=EventSection.RECEPTION.value,
                    method="WALK_IN" if walk_in else "QR_SCAN",
                    arrived_count=cnt,
                    staff_name="Priya Desk",
                    timestamp=now - timedelta(minutes=15 + idx * 7),
                )
            )
        created_guests.append(g)

    gifts = [
        GiftPreference(
            wedding_id=wedding.id,
            name="Artisan Espresso & Pour-Over Station",
            category="Home Appliances",
            description="Minimalist cream ceramic espresso maker for slow Sunday mornings in our new home.",
            estimated_price="₹38,000",
            external_link="https://example.com/espresso",
            image_url="/images/gift-showcase.jpg",
        ),
        GiftPreference(
            wedding_id=wedding.id,
            name="Crystal Champagne Flutes (Set of 6)",
            category="Kitchen Equipment",
            description="Hand-blown lead-free fluted crystal glasses with subtle gold-rimmed bases.",
            estimated_price="₹9,500",
            external_link="https://example.com/flutes",
            image_url="",
        ),
        GiftPreference(
            wedding_id=wedding.id,
            name="Linen Heirloom Dinnerware Set",
            category="Kitchen Equipment",
            description="18-piece warm ivory stoneware dinnerware crafted for intimate family dinners.",
            estimated_price="₹14,000",
            external_link="",
            image_url="",
        ),
        GiftPreference(
            wedding_id=wedding.id,
            name="Taj Experiences Holiday Voucher",
            category="Gift Vouchers",
            description="Towards our quiet coastal honeymoon retreat in Udaipur or Goa.",
            estimated_price="₹25,000",
            external_link="https://example.com/voucher",
            image_url="",
        ),
        GiftPreference(
            wedding_id=wedding.id,
            name="Champagne Brass Table Lamp Pair",
            category="Home Decoration",
            description="Warm pleated-silk lamps with brushed champagne brass stems.",
            estimated_price="₹16,500",
            external_link="",
            image_url="",
        ),
        GiftPreference(
            wedding_id=wedding.id,
            name="Oak & Bouclé Accent Lounge Chair",
            category="Furniture",
            description="Soft ivory bouclé reading chair for our sunlit balcony corner.",
            estimated_price="₹29,000",
            external_link="",
            image_url="",
        ),
    ]
    db.add_all(gifts)

    announcements = [
        Announcement(
            wedding_id=wedding.id,
            event_section=EventSection.MARRIAGE.value,
            title="Ceremony Arrival & Welcome Drinks",
            message="Please join us at Ivory Courtyard Gardens from 10:00 AM for rose-water coolers and classical sitar music before the Muhurtham begins at 10:30 AM.",
            priority="IMPORTANT",
        ),
        Announcement(
            wedding_id=wedding.id,
            event_section=EventSection.MARRIAGE.value,
            title="Wheelchair & Elderly Valet Assistance",
            message="Dedicated step-free golf carts and valet volunteers await at Gate 2 (South Courtyard) for all guests needing accessibility assistance.",
            priority="INFO",
        ),
    ]
    db.add_all(announcements)

    db.commit()

    # Run genuine Google OR-Tools AI seating allocation for Reception & Marriage separately!
    run_ai_seating_allocation(db, wedding.id, EventSection.RECEPTION.value, preserve_locked=True, include_active_emergency=False, actor="AI Initial Setup")
    run_ai_seating_allocation(db, wedding.id, EventSection.MARRIAGE.value, preserve_locked=True, include_active_emergency=False, actor="AI Initial Setup")
