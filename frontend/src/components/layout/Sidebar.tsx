import React, { useState } from 'react';
import {
  Accessibility,
  AlertOctagon,
  CalendarHeart,
  ChevronDown,
  Crown,
  Gift,
  LayoutDashboard,
  LayoutGrid,
  LogOut,
  Megaphone,
  QrCode,
  ShieldAlert,
  Sparkles,
  Users,
  X,
} from 'lucide-react';
import { AnimatePresence, motion } from 'framer-motion';

export type NavRoute =
  | 'reception-overview'
  | 'reception-guests'
  | 'reception-checkin'
  | 'reception-ai'
  | 'reception-map'
  | 'reception-tables'
  | 'reception-wheelchair'
  | 'reception-priority'
  | 'reception-overflow'
  | 'reception-damage'
  | 'marriage-details'
  | 'marriage-guests'
  | 'marriage-map'
  | 'marriage-announcements'
  | 'gift-ideas';

interface SidebarProps {
  activeRoute: NavRoute;
  onSelect: (route: NavRoute) => void;
  weddingName: string;
  organiserCode: string;
  damageAlertCount: number;
  overflowAlertCount: number;
  onLogout: () => void;
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

export function Sidebar({
  activeRoute,
  onSelect,
  weddingName,
  organiserCode,
  damageAlertCount,
  overflowAlertCount,
  onLogout,
  mobileOpen,
  onCloseMobile,
}: SidebarProps) {
  const [openSection, setOpenSection] = useState<Record<string, boolean>>({
    RECEPTION: true,
    MARRIAGE: true,
    GIFTS: true,
  });

  const toggle = (key: string) =>
    setOpenSection((prev) => ({ ...prev, [key]: !prev[key] }));

  const receptionItems: Array<{ id: NavRoute; label: string; icon: React.ReactNode; badge?: number; badgeTone?: 'red' | 'gold' }> = [
    { id: 'reception-overview', label: 'Reception Overview', icon: <LayoutDashboard className="h-4 w-4" /> },
    { id: 'reception-guests', label: 'Guest Registrations', icon: <Users className="h-4 w-4" /> },
    { id: 'reception-checkin', label: 'QR Check-In', icon: <QrCode className="h-4 w-4" /> },
    { id: 'reception-ai', label: 'AI Seating Engine', icon: <Sparkles className="h-4 w-4" /> },
    { id: 'reception-map', label: 'Seating Chart', icon: <LayoutGrid className="h-4 w-4" /> },
    { id: 'reception-tables', label: 'Table Availability', icon: <LayoutGrid className="h-4 w-4" /> },
    { id: 'reception-wheelchair', label: 'Wheelchair Seating', icon: <Accessibility className="h-4 w-4" /> },
    { id: 'reception-priority', label: 'Priority Seating', icon: <Crown className="h-4 w-4" /> },
    {
      id: 'reception-overflow',
      label: 'Overflow & Emergency',
      icon: <ShieldAlert className="h-4 w-4" />,
      badge: overflowAlertCount || undefined,
      badgeTone: 'gold',
    },
    {
      id: 'reception-damage',
      label: 'Table Damage Alerts',
      icon: <AlertOctagon className="h-4 w-4" />,
      badge: damageAlertCount || undefined,
      badgeTone: 'red',
    },
  ];

  const marriageItems: Array<{ id: NavRoute; label: string; icon: React.ReactNode }> = [
    { id: 'marriage-details', label: 'Event & Venue Details', icon: <CalendarHeart className="h-4 w-4" /> },
    { id: 'marriage-guests', label: 'Attendance & Families', icon: <Users className="h-4 w-4" /> },
    { id: 'marriage-map', label: 'Marriage Seating Chart', icon: <LayoutGrid className="h-4 w-4" /> },
    { id: 'marriage-announcements', label: 'Announcements', icon: <Megaphone className="h-4 w-4" /> },
  ];

  const handleNav = (id: NavRoute) => {
    onSelect(id);
    onCloseMobile();
  };

  const content = (
    <aside className="flex h-full w-72 flex-col border-r border-[#C5A059]/22 bg-gradient-to-b from-[#FFFDFA] via-[#FAF7F2] to-[#F5EFE6]">
      {/* Brand header */}
      <div className="flex items-center justify-between border-b border-[#EFE9DD] px-5 py-5">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-gradient-to-br from-[#C5A059] to-[#A47E3A] text-white shadow-md">
            <Sparkles className="h-5 w-5" />
          </div>
          <div>
            <div className="font-display text-2xl font-semibold leading-none text-[#3A3127]">
              WedWise <span className="italic text-[#A47E3A]">AI</span>
            </div>
            <div className="mt-1 text-[10px] font-semibold uppercase tracking-[0.2em] text-[#8A7B69]">
              Organiser Studio
            </div>
          </div>
        </div>
        <button
          onClick={onCloseMobile}
          className="rounded-full p-1.5 text-[#6B5D4D] hover:bg-[#EFE9DD] lg:hidden"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      {/* Wedding chip */}
      <div className="mx-4 mt-4 rounded-2xl border border-[#C5A059]/25 bg-white/80 p-3.5 shadow-sm">
        <div className="truncate font-display text-base font-semibold text-[#3A3127]">
          {weddingName}
        </div>
        <div className="mt-1 flex items-center justify-between text-[11px] text-[#6B5D4D]">
          <span>Event Code</span>
          <span className="rounded-md bg-[#FBF3E0] px-2 py-0.5 font-mono text-[11px] font-semibold text-[#8E6B24]">
            {organiserCode}
          </span>
        </div>
      </div>

      {/* EXACTLY THREE MAIN NAVIGATION SECTIONS */}
      <nav className="mt-4 flex-1 space-y-3 overflow-y-auto px-3 pb-4">
        {/* SECTION 1: RECEPTION */}
        <div>
          <button
            type="button"
            onClick={() => toggle('RECEPTION')}
            className="flex w-full items-center justify-between rounded-xl px-3 py-2 text-[11px] font-bold uppercase tracking-[0.18em] text-[#9D7B3B] transition hover:bg-[#EFE9DD]/70"
          >
            <span>1. Reception</span>
            <ChevronDown
              className={`h-3.5 w-3.5 transition-transform ${openSection.RECEPTION ? 'rotate-0' : '-rotate-90'}`}
            />
          </button>
          <AnimatePresence initial={false}>
            {openSection.RECEPTION && (
              <motion.div
                initial={{ opacity: 0, height: 0 }}
                animate={{ opacity: 1, height: 'auto' }}
                exit={{ opacity: 0, height: 0 }}
                className="mt-1 space-y-0.5 overflow-hidden"
              >
                {receptionItems.map((item) => {
                  const active = activeRoute === item.id;
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => handleNav(item.id)}
                      className={`flex w-full items-center justify-between rounded-xl px-3.5 py-2.5 text-left text-[13px] font-medium transition ${
                        active
                          ? 'bg-gradient-to-r from-[#C5A059]/18 to-[#F2D7D9]/25 text-[#3A3127] shadow-sm ring-1 ring-[#C5A059]/35'
                          : 'text-[#6B5D4D] hover:bg-[#EFE9DD]/75 hover:text-[#3A3127]'
                      }`}
                    >
                      <span className="flex items-center gap-2.5">
                        <span className={active ? 'text-[#A47E3A]' : 'text-[#8C7B68]'}>
                          {item.icon}
                        </span>
                        {item.label}
                      </span>
                      {item.badge ? (
                        <span
                          className={`flex h-5 min-w-5 items-center justify-center rounded-full px-1.5 text-[10px] font-bold text-white ${
                            item.badgeTone === 'red' ? 'bg-[#B84A4A]' : 'bg-[#C5A059]'
                          }`}
                        >
                          {item.badge}
                        </span>
                      ) : null}
                    </button>
                  );
                })}
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        {/* SECTION 2: MARRIAGE */}
        <div className="border-t border-[#EFE9DD] pt-2">
          <button
            type="button"
            onClick={() => toggle('MARRIAGE')}
            className="flex w-full items-center justify-between rounded-xl px-3 py-2 text-[11px] font-bold uppercase tracking-[0.18em] text-[#9D7B3B] transition hover:bg-[#EFE9DD]/70"
          >
            <span>2. Marriage</span>
            <ChevronDown
              className={`h-3.5 w-3.5 transition-transform ${openSection.MARRIAGE ? 'rotate-0' : '-rotate-90'}`}
            />
          </button>
          <AnimatePresence initial={false}>
            {openSection.MARRIAGE && (
              <motion.div
                initial={{ opacity: 0, height: 0 }}
                animate={{ opacity: 1, height: 'auto' }}
                exit={{ opacity: 0, height: 0 }}
                className="mt-1 space-y-0.5 overflow-hidden"
              >
                {marriageItems.map((item) => {
                  const active = activeRoute === item.id;
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => handleNav(item.id)}
                      className={`flex w-full items-center gap-2.5 rounded-xl px-3.5 py-2.5 text-left text-[13px] font-medium transition ${
                        active
                          ? 'bg-gradient-to-r from-[#C5A059]/18 to-[#F2D7D9]/25 text-[#3A3127] shadow-sm ring-1 ring-[#C5A059]/35'
                          : 'text-[#6B5D4D] hover:bg-[#EFE9DD]/75 hover:text-[#3A3127]'
                      }`}
                    >
                      <span className={active ? 'text-[#A47E3A]' : 'text-[#8C7B68]'}>
                        {item.icon}
                      </span>
                      {item.label}
                    </button>
                  );
                })}
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        {/* SECTION 3: GIFT IDEAS */}
        <div className="border-t border-[#EFE9DD] pt-2">
          <button
            type="button"
            onClick={() => toggle('GIFTS')}
            className="flex w-full items-center justify-between rounded-xl px-3 py-2 text-[11px] font-bold uppercase tracking-[0.18em] text-[#9D7B3B] transition hover:bg-[#EFE9DD]/70"
          >
            <span>3. Gift Ideas</span>
            <ChevronDown
              className={`h-3.5 w-3.5 transition-transform ${openSection.GIFTS ? 'rotate-0' : '-rotate-90'}`}
            />
          </button>
          <AnimatePresence initial={false}>
            {openSection.GIFTS && (
              <motion.div
                initial={{ opacity: 0, height: 0 }}
                animate={{ opacity: 1, height: 'auto' }}
                exit={{ opacity: 0, height: 0 }}
                className="mt-1 overflow-hidden"
              >
                <button
                  type="button"
                  onClick={() => handleNav('gift-ideas')}
                  className={`flex w-full items-center gap-2.5 rounded-xl px-3.5 py-2.5 text-left text-[13px] font-medium transition ${
                    activeRoute === 'gift-ideas'
                      ? 'bg-gradient-to-r from-[#C5A059]/18 to-[#F2D7D9]/25 text-[#3A3127] shadow-sm ring-1 ring-[#C5A059]/35'
                      : 'text-[#6B5D4D] hover:bg-[#EFE9DD]/75 hover:text-[#3A3127]'
                  }`}
                >
                  <Gift className={`h-4 w-4 ${activeRoute === 'gift-ideas' ? 'text-[#A47E3A]' : 'text-[#8C7B68]'}`} />
                  Gift Preferences
                </button>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </nav>

      {/* Sign out */}
      <div className="border-t border-[#EFE9DD] p-4">
        <button
          type="button"
          onClick={onLogout}
          className="flex w-full items-center justify-center gap-2 rounded-xl border border-[#E2D8C7] bg-white px-4 py-2.5 text-xs font-semibold text-[#6B5D4D] transition hover:border-[#C98D94] hover:bg-[#F9ECEE] hover:text-[#9D5962]"
        >
          <LogOut className="h-3.5 w-3.5" />
          Sign Out of Studio
        </button>
      </div>
    </aside>
  );

  return (
    <>
      <div className="hidden h-screen shrink-0 lg:sticky lg:top-0 lg:block">{content}</div>
      <AnimatePresence>
        {mobileOpen && (
          <div className="fixed inset-0 z-50 flex lg:hidden">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={onCloseMobile}
              className="absolute inset-0 bg-[#2E251C]/45 backdrop-blur-xs"
            />
            <motion.div
              initial={{ x: -300 }}
              animate={{ x: 0 }}
              exit={{ x: -300 }}
              transition={{ type: 'spring', stiffness: 280, damping: 30 }}
              className="relative z-10 h-full"
            >
              {content}
            </motion.div>
          </div>
        )}
      </AnimatePresence>
    </>
  );
}
