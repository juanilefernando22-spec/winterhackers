import React from 'react';
import { motion } from 'framer-motion';
import {
  Accessibility,
  AlertOctagon,
  ArrowRight,
  CalendarHeart,
  Crown,
  Gift,
  QrCode,
  ShieldCheck,
  Sparkles,
  Users,
} from 'lucide-react';
import { BotanicalCorner, FloralDivider } from '../components/ui/MotionPrimitives';

interface LandingPageProps {
  onOpenOrganiserLogin: () => void;
  onOpenOrganiserSetup: () => void;
  onOpenGuestPortal: () => void;
}

export function LandingPage({
  onOpenOrganiserLogin,
  onOpenOrganiserSetup,
  onOpenGuestPortal,
}: LandingPageProps) {
  const features = [
    {
      icon: <Sparkles className="h-5 w-5 text-[#A47E3A]" />,
      title: 'OR-Tools AI Seating Engine',
      desc: 'Constraint-optimised seat allocation uniting families, honouring VIP priority rows, and never exceeding table capacity.',
    },
    {
      icon: <Accessibility className="h-5 w-5 text-[#2F6189]" />,
      title: 'Wheelchair-First Accessibility',
      desc: 'Dedicated reserved spaces near step-free entrances that are never overwritten by standard seating.',
    },
    {
      icon: <QrCode className="h-5 w-5 text-[#356945]" />,
      title: 'QR Entrance Check-In',
      desc: 'Live camera QR scanning and manual fallback lookup with instant table directions and duplicate check-in protection.',
    },
    {
      icon: <AlertOctagon className="h-5 w-5 text-[#9E3535]" />,
      title: 'Damage Alerts & Overflow',
      desc: 'Instant red alerts for damaged tables and approval-gated emergency reserve tables for surprise walk-ins.',
    },
    {
      icon: <CalendarHeart className="h-5 w-5 text-[#9D5962]" />,
      title: 'Dual Event Workspaces',
      desc: 'Separately configurable Reception and Marriage seating charts, venues, schedules, and announcements.',
    },
    {
      icon: <Gift className="h-5 w-5 text-[#A47E3A]" />,
      title: 'Curated Gift Ideas',
      desc: 'Upload imagery and optional suggestions guests can browse privately—gracefully framed as optional wishes.',
    },
  ];

  return (
    <div className="min-h-screen bg-[#FAF7F2] text-[#3A3127]">
      {/* Elegant Header */}
      <header className="sticky top-0 z-30 border-b border-[#C5A059]/18 bg-[#FAF7F2]/85 backdrop-blur-md">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-5 py-4 md:px-8">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-gradient-to-br from-[#C5A059] to-[#A47E3A] text-white shadow-md">
              <Sparkles className="h-5 w-5" />
            </div>
            <div>
              <div className="font-display text-2xl font-semibold leading-none">
                WedWise <span className="italic text-[#A47E3A]">AI</span>
              </div>
              <div className="text-[10px] font-semibold uppercase tracking-[0.2em] text-[#8A7B69]">
                Smart Wedding Seating
              </div>
            </div>
          </div>

          <div className="flex items-center gap-2.5 sm:gap-3">
            <button
              onClick={onOpenGuestPortal}
              className="rounded-full border border-[#C5A059]/40 bg-white/90 px-4 py-2 text-xs font-semibold text-[#3A3127] transition hover:bg-[#FBF3E0] sm:text-sm"
            >
              Guest Portal
            </button>
            <button
              onClick={onOpenOrganiserLogin}
              className="champagne-btn rounded-full px-4 py-2 text-xs font-semibold sm:px-5 sm:text-sm"
            >
              Organiser Login
            </button>
          </div>
        </div>
      </header>

      {/* Hero Section with Luxury Reception Backdrop */}
      <section className="relative overflow-hidden">
        <div className="relative min-h-[620px] w-full">
          <img
            src="/images/reception-hero.jpg"
            alt="Luxury wedding reception ballroom"
            className="absolute inset-0 h-full w-full object-cover object-center"
          />
          <div className="absolute inset-0 bg-gradient-to-r from-[#FAF7F2]/96 via-[#FAF7F2]/88 to-[#FAF7F2]/25" />
          <div className="absolute inset-x-0 bottom-0 h-28 bg-gradient-to-t from-[#FAF7F2] to-transparent" />

          <div className="relative mx-auto flex max-w-7xl flex-col justify-center px-5 py-20 md:px-8 lg:py-28">
            <motion.div
              initial={{ opacity: 0, y: 18 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.65, ease: [0.22, 1, 0.36, 1] }}
              className="max-w-2xl"
            >
              <div className="mb-5 inline-flex items-center gap-2 rounded-full border border-[#C5A059]/35 bg-white/85 px-4 py-1.5 text-xs font-semibold uppercase tracking-[0.18em] text-[#9D7B3B] shadow-2xs">
                <Crown className="h-3.5 w-3.5" />
                Powered by Google OR-Tools Optimization
              </div>

              <h1 className="font-display text-5xl font-semibold leading-[1.06] text-[#3A3127] sm:text-6xl lg:text-7xl">
                Graceful Seating, <br />
                <span className="italic text-[#A47E3A]">Intelligently</span> Choreographed.
              </h1>

              <p className="mt-6 max-w-xl text-base leading-relaxed text-[#5C4E3F] sm:text-lg">
                An editorial-grade wedding management suite uniting AI constraint-based table
                planning, wheelchair-first accessibility, QR entrance check-in, real-time overflow
                protection, and separate Reception &amp; Marriage floor plans.
              </p>

              {/* Dual Portal CTAs */}
              <div className="mt-8 flex flex-col gap-3 sm:flex-row sm:items-center">
                <button
                  onClick={onOpenOrganiserSetup}
                  className="champagne-btn inline-flex items-center justify-center gap-2 rounded-full px-7 py-3.5 text-sm font-semibold"
                >
                  Create a Wedding Event
                  <ArrowRight className="h-4 w-4" />
                </button>
                <button
                  onClick={onOpenGuestPortal}
                  className="inline-flex items-center justify-center gap-2 rounded-full border border-[#C5A059]/50 bg-white/90 px-7 py-3.5 text-sm font-semibold text-[#3A3127] shadow-sm transition hover:bg-[#F9ECEE]"
                >
                  <Users className="h-4 w-4 text-[#9D5962]" />
                  Guest RSVP &amp; QR Pass
                </button>
              </div>

              {/* Instant Demo Credentials Card */}
              <div className="mt-8 inline-block rounded-2xl border border-[#C5A059]/30 bg-white/85 px-5 py-3.5 text-xs shadow-sm backdrop-blur-sm">
                <div className="mb-1.5 font-semibold uppercase tracking-[0.14em] text-[#9D7B3B]">
                  Live Pre-Seeded Demo Wedding: WED-2026-A82K9
                </div>
                <div className="flex flex-wrap gap-x-6 gap-y-1 text-[#5C4E3F]">
                  <span>
                    <strong>Organiser:</strong> elena@wedwise.ai / Wedding2026!
                  </span>
                  <span>
                    <strong>Guest:</strong> Code WED-2026-A82K9 · INV-101 · 9876543210
                  </span>
                </div>
              </div>
            </motion.div>
          </div>
        </div>
      </section>

      {/* Dual Portals Showcase */}
      <section className="relative mx-auto max-w-7xl px-5 py-16 md:px-8">
        <div className="text-center">
          <span className="text-xs font-bold uppercase tracking-[0.22em] text-[#9D7B3B]">
            Two Dedicated Portals
          </span>
          <h2 className="mt-2 font-display text-4xl font-semibold text-[#3A3127] sm:text-5xl">
            Tailored for Hosts &amp; Honoured Guests
          </h2>
          <FloralDivider className="mt-4" />
        </div>

        <div className="mt-12 grid gap-6 md:grid-cols-2">
          <div className="luxury-card luxury-card-hover relative overflow-hidden p-8">
            <BotanicalCorner className="absolute -right-4 -top-4" />
            <div className="inline-flex h-12 w-12 items-center justify-center rounded-2xl bg-[#FBF3E0] text-[#A47E3A]">
              <ShieldCheck className="h-6 w-6" />
            </div>
            <h3 className="mt-5 font-display text-3xl font-semibold text-[#3A3127]">
              Organiser Studio
            </h3>
            <p className="mt-2 text-sm leading-relaxed text-[#6B5D4D]">
              Secure credentialed access to your unique wedding event. Run Google OR-Tools seating
              allocations, monitor damaged tables, approve emergency overflow seating, scan guest
              QRs, and manage separate Reception &amp; Marriage floor plans.
            </p>
            <div className="mt-6 flex flex-wrap gap-3">
              <button
                onClick={onOpenOrganiserLogin}
                className="champagne-btn rounded-full px-5 py-2.5 text-sm font-semibold"
              >
                Organiser Sign In
              </button>
              <button
                onClick={onOpenOrganiserSetup}
                className="rounded-full border border-[#E2D8C7] bg-white px-5 py-2.5 text-sm font-semibold text-[#3A3127] hover:bg-[#EFE9DD]"
              >
                New Wedding Setup
              </button>
            </div>
          </div>

          <div className="luxury-card luxury-card-hover relative overflow-hidden p-8">
            <BotanicalCorner className="absolute -right-4 -top-4 rotate-12" />
            <div className="inline-flex h-12 w-12 items-center justify-center rounded-2xl bg-[#F9ECEE] text-[#9D5962]">
              <QrCode className="h-6 w-6" />
            </div>
            <h3 className="mt-5 font-display text-3xl font-semibold text-[#3A3127]">
              Guest RSVP &amp; Entry Portal
            </h3>
            <p className="mt-2 text-sm leading-relaxed text-[#6B5D4D]">
              Register with your invitation ID &amp; unique Wedding Code, share wheelchair or
              family seating needs, and instantly download your personal QR entrance pass. Strictly
              private—only your own table details are visible.
            </p>
            <div className="mt-6 flex flex-wrap gap-3">
              <button
                onClick={onOpenGuestPortal}
                className="rounded-full bg-[#3A3127] px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-[#2A231B]"
              >
                Open Guest Portal
              </button>
            </div>
          </div>
        </div>
      </section>

      {/* Capabilities Grid */}
      <section className="border-y border-[#EFE9DD] bg-white/60 py-16">
        <div className="mx-auto max-w-7xl px-5 md:px-8">
          <div className="mb-10 text-center">
            <span className="text-xs font-bold uppercase tracking-[0.22em] text-[#9D7B3B]">
              Crafted for Flawless Celebrations
            </span>
            <h2 className="mt-2 font-display text-4xl font-semibold text-[#3A3127]">
              Intelligent Event Precision
            </h2>
          </div>

          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {features.map((f) => (
              <div key={f.title} className="luxury-card luxury-card-hover p-6">
                <div className="inline-flex h-11 w-11 items-center justify-center rounded-2xl bg-[#FAF7F2] ring-1 ring-[#C5A059]/20">
                  {f.icon}
                </div>
                <h3 className="mt-4 font-display text-2xl font-semibold text-[#3A3127]">
                  {f.title}
                </h3>
                <p className="mt-2 text-sm leading-relaxed text-[#6B5D4D]">{f.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Editorial Marriage Imagery Band */}
      <section className="mx-auto max-w-7xl px-5 py-16 md:px-8">
        <div className="grid items-center gap-8 overflow-hidden rounded-[2rem] border border-[#C5A059]/25 bg-white shadow-lg lg:grid-cols-2">
          <div className="h-72 lg:h-full">
            <img
              src="/images/ceremony-hero.jpg"
              alt="Sunlit courtyard wedding ceremony"
              className="h-full w-full object-cover"
            />
          </div>
          <div className="p-8 md:p-12">
            <span className="text-xs font-bold uppercase tracking-[0.22em] text-[#9D7B3B]">
              Ceremony • Reception • Gift Registry
            </span>
            <h2 className="mt-3 font-display text-4xl font-semibold leading-tight text-[#3A3127]">
              Every Moment, Every Seat, <br />
              <span className="italic text-[#A47E3A]">Effortlessly Harmonised.</span>
            </h2>
            <p className="mt-4 text-sm leading-relaxed text-[#6B5D4D]">
              Whether welcoming 80 intimate family members or orchestrating a 500-guest royal
              reception, WedWise AI keeps every wheelchair pathway clear, every family together,
              and every emergency contingency one click away.
            </p>
            <button
              onClick={onOpenOrganiserSetup}
              className="champagne-btn mt-6 inline-flex items-center gap-2 rounded-full px-6 py-3 text-sm font-semibold"
            >
              Launch Your Wedding Studio
              <ArrowRight className="h-4 w-4" />
            </button>
          </div>
        </div>
      </section>

      <footer className="border-t border-[#EFE9DD] bg-[#F5EFE6] py-8 text-center text-xs text-[#7A6B5A]">
        <div className="font-display text-xl font-semibold text-[#3A3127]">
          WedWise <span className="italic text-[#A47E3A]">AI</span>
        </div>
        <p className="mt-1">Smart Wedding Seating Planner · Built with React, FastAPI &amp; Google OR-Tools</p>
      </footer>
    </div>
  );
}
