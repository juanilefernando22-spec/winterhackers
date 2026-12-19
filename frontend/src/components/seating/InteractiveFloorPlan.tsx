import React, { useState } from 'react';
import { Accessibility, AlertTriangle, Crown, GripHorizontal, Lock, ShieldAlert, Users } from 'lucide-react';
import type { EventSection, TableItem } from '../../types';
import { StatusBadge } from '../ui/MotionPrimitives';

const UNAVAILABLE = new Set(['DAMAGED', 'UNDER_MAINTENANCE', 'UNAVAILABLE']);

export function getTableColorClasses(table: TableItem): {
  bg: string;
  border: string;
  ring: string;
  label: string;
  dot: string;
} {
  if (UNAVAILABLE.has(table.condition)) {
    return {
      bg: 'bg-[#FCEBEB]',
      border: 'border-[#B84A4A]',
      ring: 'ring-[#B84A4A]/25',
      label: 'Damaged / Unavailable',
      dot: 'bg-[#B84A4A]',
    };
  }
  if (!table.is_active && table.is_emergency) {
    return {
      bg: 'bg-[#FBF6EB]',
      border: 'border-dashed border-[#C5A059]',
      ring: 'ring-[#C5A059]/20',
      label: 'Emergency Reserve (Inactive)',
      dot: 'bg-[#C5A059]',
    };
  }
  if (table.is_priority_zone || table.is_front_row) {
    return {
      bg: 'bg-[#FBF3E0]',
      border: 'border-[#C5A059]',
      ring: 'ring-[#C5A059]/25',
      label: 'Priority Seating',
      dot: 'bg-[#C5A059]',
    };
  }
  if (table.is_accessible && table.wheelchair_slots > 0 && table.occupied_count < table.capacity) {
    return {
      bg: 'bg-[#EBF2F8]',
      border: 'border-[#4D7EA8]',
      ring: 'ring-[#4D7EA8]/25',
      label: 'Wheelchair Accessible',
      dot: 'bg-[#4D7EA8]',
    };
  }
  if (table.occupied_count >= table.capacity) {
    return {
      bg: 'bg-[#ECEAE7]',
      border: 'border-[#7A7269]',
      ring: 'ring-[#7A7269]/20',
      label: 'Full / Occupied',
      dot: 'bg-[#7A7269]',
    };
  }
  return {
    bg: 'bg-[#EAF5ED]',
    border: 'border-[#5A8F69]',
    ring: 'ring-[#5A8F69]/25',
    label: 'Available',
    dot: 'bg-[#5A8F69]',
  };
}

interface InteractiveFloorPlanProps {
  tables: TableItem[];
  section: EventSection;
  onSelectTable: (table: TableItem) => void;
  onMoveGuest: (guestId: number, fromTableId: number, toTableId: number) => Promise<void>;
  onRepositionTable?: (tableId: number, posX: number, posY: number) => Promise<void>;
  selectedTableId?: number | null;
}

export function InteractiveFloorPlan({
  tables,
  section,
  onSelectTable,
  onMoveGuest,
  selectedTableId,
}: InteractiveFloorPlanProps) {
  const [dragGuest, setDragGuest] = useState<{ guestId: number; fromTableId: number; name: string } | null>(null);
  const [hoverTableId, setHoverTableId] = useState<number | null>(null);

  const activeTables = tables.filter((t) => !(t.is_emergency && !t.is_active));
  const reserveEmergency = tables.filter((t) => t.is_emergency && !t.is_active);

  const handleDrop = async (targetTable: TableItem) => {
    setHoverTableId(null);
    if (!dragGuest) return;
    if (dragGuest.fromTableId === targetTable.id) {
      setDragGuest(null);
      return;
    }
    await onMoveGuest(dragGuest.guestId, dragGuest.fromTableId, targetTable.id);
    setDragGuest(null);
  };

  return (
    <div className="space-y-4">
      {/* Legend matching exact required colour system */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#EFE9DD] bg-white px-4 py-3">
        <div className="flex flex-wrap items-center gap-4 text-xs font-medium text-[#5A4E40]">
          <span className="flex items-center gap-1.5">
            <span className="h-3 w-3 rounded-full bg-[#5A8F69]" /> Available
          </span>
          <span className="flex items-center gap-1.5">
            <span className="h-3 w-3 rounded-full bg-[#C5A059]" /> Priority Seating
          </span>
          <span className="flex items-center gap-1.5">
            <span className="h-3 w-3 rounded-full bg-[#4D7EA8]" /> Wheelchair Accessible
          </span>
          <span className="flex items-center gap-1.5">
            <span className="h-3 w-3 rounded-full bg-[#B84A4A]" /> Damaged / Unavailable
          </span>
          <span className="flex items-center gap-1.5">
            <span className="h-3 w-3 rounded-full bg-[#7A7269]" /> Occupied
          </span>
        </div>
        <div className="text-[11px] text-[#8A7B69]">
          Click a table to inspect • Drag any guest chip onto another table to reassign
        </div>
      </div>

      {/* Stage / Mandap header indicator */}
      <div className="luxury-card floral-dot-bg overflow-x-auto p-5">
        <div className="mx-auto min-w-[720px] max-w-[1060px]">
          <div className="mx-auto mb-6 flex max-w-md flex-col items-center rounded-2xl border border-[#C5A059]/40 bg-gradient-to-r from-[#FBF3E0] via-white to-[#F9ECEE] px-6 py-3 shadow-sm">
            <span className="text-[10px] font-bold uppercase tracking-[0.26em] text-[#9D7B3B]">
              {section === 'RECEPTION' ? 'Grand Reception Stage & Sweetheart Table' : 'Sacred Mandap & Ceremony Stage'}
            </span>
            <span className="mt-0.5 font-display text-sm italic text-[#6B5D4D]">
              Step-Free Accessible Pathway Along Both Sides
            </span>
          </div>

          {/* Interactive Table Grid */}
          <div className="grid grid-cols-2 gap-5 sm:grid-cols-3 md:grid-cols-4">
            {activeTables.map((t) => {
              const cls = getTableColorClasses(t);
              const isSelected = selectedTableId === t.id;
              const isDropTarget = hoverTableId === t.id && dragGuest && dragGuest.fromTableId !== t.id;
              return (
                <div
                  key={t.id}
                  onClick={() => onSelectTable(t)}
                  onDragOver={(e) => {
                    if (dragGuest) {
                      e.preventDefault();
                      setHoverTableId(t.id);
                    }
                  }}
                  onDragLeave={() => setHoverTableId(null)}
                  onDrop={(e) => {
                    e.preventDefault();
                    handleDrop(t);
                  }}
                  className={`group relative cursor-pointer rounded-3xl border-2 p-4 transition-all ${cls.bg} ${cls.border} ${
                    isSelected ? 'ring-4 ring-[#C5A059]/45 shadow-lg' : 'shadow-sm hover:shadow-md'
                  } ${isDropTarget ? 'scale-[1.03] ring-4 ring-[#5A8F69]/45' : ''} ${
                    UNAVAILABLE.has(t.condition) ? 'alert-pulse-red' : ''
                  }`}
                >
                  {/* Top row */}
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="flex items-center gap-1.5">
                        <span className="font-mono text-xs font-bold text-[#3A3127]">{t.table_code}</span>
                        {t.is_front_row && <Crown className="h-3.5 w-3.5 text-[#A47E3A]" />}
                        {t.wheelchair_slots > 0 && <Accessibility className="h-3.5 w-3.5 text-[#2F6189]" />}
                        {t.is_emergency && <ShieldAlert className="h-3.5 w-3.5 text-[#9D7B3B]" />}
                        {UNAVAILABLE.has(t.condition) && <AlertTriangle className="h-3.5 w-3.5 text-[#B84A4A]" />}
                      </div>
                      <div className="mt-0.5 truncate font-display text-base font-semibold text-[#3A3127]">
                        {t.label}
                      </div>
                    </div>
                    <span className="rounded-full bg-white/85 px-2 py-0.5 text-[11px] font-bold text-[#3A3127] shadow-2xs">
                      {t.occupied_count}/{t.capacity}
                    </span>
                  </div>

                  {/* Visual seat dots around a mini round/rect table */}
                  <div className="my-3 flex flex-wrap justify-center gap-1.5 rounded-2xl bg-white/65 p-2.5">
                    {t.seats.map((seat) => {
                      let dotColor = 'bg-[#5A8F69]'; // green available
                      if (UNAVAILABLE.has(t.condition)) dotColor = 'bg-[#B84A4A]';
                      else if (seat.is_reserved_wheelchair && seat.is_occupied) dotColor = 'bg-[#254E70] ring-2 ring-[#4D7EA8]';
                      else if (seat.is_reserved_wheelchair) dotColor = 'bg-[#4D7EA8]';
                      else if (seat.is_occupied) dotColor = 'bg-[#7A7269]';
                      else if (seat.seat_type === 'PRIORITY') dotColor = 'bg-[#C5A059]';

                      return (
                        <div
                          key={seat.id}
                          title={`Seat ${seat.seat_number}${seat.is_reserved_wheelchair ? ' (Wheelchair)' : ''}: ${seat.occupant_name || 'Available'}`}
                          className={`flex h-6 w-6 items-center justify-center rounded-full text-[9px] font-bold text-white shadow-2xs transition ${dotColor}`}
                        >
                          {seat.seat_number}
                        </div>
                      );
                    })}
                  </div>

                  {/* Draggable guest chips */}
                  <div className="space-y-1">
                    {t.assigned_guests.slice(0, 3).map((g) => (
                      <div
                        key={g.guest_id}
                        draggable
                        onDragStart={(e) => {
                          e.stopPropagation();
                          setDragGuest({ guestId: g.guest_id, fromTableId: t.id, name: g.full_name });
                        }}
                        onDragEnd={() => {
                          setDragGuest(null);
                          setHoverTableId(null);
                        }}
                        onClick={(e) => e.stopPropagation()}
                        title="Drag to move this party to another table"
                        className="flex cursor-grab items-center justify-between gap-1 rounded-xl border border-white/80 bg-white/90 px-2 py-1 text-[11px] font-medium text-[#3A3127] shadow-2xs active:cursor-grabbing"
                      >
                        <span className="flex items-center gap-1 truncate">
                          <GripHorizontal className="h-3 w-3 shrink-0 text-[#A0907E]" />
                          <span className="truncate">{g.full_name}</span>
                        </span>
                        <span className="flex shrink-0 items-center gap-0.5 text-[10px] text-[#6B5D4D]">
                          {g.is_locked && <Lock className="h-2.5 w-2.5 text-[#A47E3A]" />}
                          <Users className="h-2.5 w-2.5" />
                          {g.seats.length}
                        </span>
                      </div>
                    ))}
                    {t.assigned_guests.length > 3 && (
                      <div className="text-center text-[10px] font-semibold text-[#6B5D4D]">
                        +{t.assigned_guests.length - 3} more guest(s)
                      </div>
                    )}
                    {t.assigned_guests.length === 0 && (
                      <div className="py-1 text-center text-[11px] italic text-[#7A6B5A]">
                        {UNAVAILABLE.has(t.condition) ? t.condition.replace('_', ' ') : 'Empty — drop guest here'}
                      </div>
                    )}
                  </div>
                </div>
              );
            })}
          </div>

          {/* Inactive Emergency Reserve Wing */}
          {reserveEmergency.length > 0 && (
            <div className="mt-6 rounded-2xl border border-dashed border-[#C5A059]/45 bg-[#FBF6EB]/70 p-4">
              <div className="mb-3 flex items-center justify-between">
                <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#9D7B3B]">
                  <ShieldAlert className="h-4 w-4" />
                  Emergency Reserve Tables (Awaiting Organiser Approval)
                </div>
                <StatusBadge label="Inactive Until Approved" tone="gold" />
              </div>
              <div className="grid gap-4 sm:grid-cols-2 md:grid-cols-4">
                {reserveEmergency.map((et) => (
                  <div
                    key={et.id}
                    onClick={() => onSelectTable(et)}
                    className="cursor-pointer rounded-2xl border border-dashed border-[#C5A059]/60 bg-white/75 p-3 opacity-85 transition hover:opacity-100"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-mono text-xs font-bold text-[#9D7B3B]">{et.table_code}</span>
                      <span className="text-[11px] text-[#6B5D4D]">{et.capacity} seats</span>
                    </div>
                    <div className="mt-0.5 font-display text-sm font-semibold text-[#3A3127]">{et.label}</div>
                    <div className="mt-1 text-[10px] text-[#8A7B69]">
                      Activate in Overflow & Emergency
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
