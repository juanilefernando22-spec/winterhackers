import React from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { DashboardData } from '../../types';

const SEAT_COLORS = ['#7A7269', '#4D7EA8', '#90B8D8', '#5A8F69'];
const ATTEND_COLORS = ['#5A8F69', '#DFC68F'];
const FOOD_COLORS = ['#C5A059', '#C98D94', '#5A8F69', '#4D7EA8', '#8C7B68'];

export function DashboardCharts({ charts }: { charts: DashboardData['charts'] }) {
  return (
    <div className="grid gap-5 lg:grid-cols-2">
      {/* Zone utilization */}
      <div className="luxury-card p-5">
        <div className="mb-3 flex items-center justify-between">
          <div>
            <h3 className="font-display text-xl font-semibold text-[#3A3127]">
              Seating Utilization by Hall Zone
            </h3>
            <p className="text-xs text-[#6B5D4D]">Occupied vs available capacity across active tables</p>
          </div>
        </div>
        <div className="h-64 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={charts.zone_utilization} margin={{ top: 8, right: 8, left: -16, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#EFE9DD" />
              <XAxis dataKey="zone" tick={{ fill: '#6B5D4D', fontSize: 11 }} axisLine={{ stroke: '#E2D8C7' }} />
              <YAxis tick={{ fill: '#6B5D4D', fontSize: 11 }} axisLine={{ stroke: '#E2D8C7' }} />
              <Tooltip
                contentStyle={{
                  backgroundColor: '#FFFDFA',
                  borderColor: '#E2D8C7',
                  borderRadius: '12px',
                  fontSize: '12px',
                }}
              />
              <Legend wrapperStyle={{ fontSize: '12px' }} />
              <Bar dataKey="occupied" name="Occupied Seats" stackId="a" fill="#C5A059" radius={[0, 0, 4, 4]} />
              <Bar dataKey="available" name="Available Seats" stackId="a" fill="#5A8F69" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Seat & Attendance Donuts */}
      <div className="grid gap-5 sm:grid-cols-2">
        <div className="luxury-card p-5">
          <h3 className="font-display text-lg font-semibold text-[#3A3127]">Seat Allocation</h3>
          <p className="mb-2 text-xs text-[#6B5D4D]">Regular & reserved wheelchair slots</p>
          <div className="h-52 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={charts.seat_allocation}
                  dataKey="value"
                  nameKey="name"
                  cx="50%"
                  cy="50%"
                  innerRadius={44}
                  outerRadius={70}
                  paddingAngle={3}
                >
                  {charts.seat_allocation.map((_, idx) => (
                    <Cell key={idx} fill={SEAT_COLORS[idx % SEAT_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#FFFDFA',
                    borderColor: '#E2D8C7',
                    borderRadius: '10px',
                    fontSize: '12px',
                  }}
                />
                <Legend wrapperStyle={{ fontSize: '11px' }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="luxury-card p-5">
          <h3 className="font-display text-lg font-semibold text-[#3A3127]">Arrival Status</h3>
          <p className="mb-2 text-xs text-[#6B5D4D]">Checked-in vs awaiting arrival</p>
          <div className="h-52 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={charts.attendance_breakdown}
                  dataKey="value"
                  nameKey="name"
                  cx="50%"
                  cy="50%"
                  innerRadius={44}
                  outerRadius={70}
                  paddingAngle={4}
                >
                  {charts.attendance_breakdown.map((_, idx) => (
                    <Cell key={idx} fill={ATTEND_COLORS[idx % ATTEND_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#FFFDFA',
                    borderColor: '#E2D8C7',
                    borderRadius: '10px',
                    fontSize: '12px',
                  }}
                />
                <Legend wrapperStyle={{ fontSize: '11px' }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Culinary preferences */}
      {charts.food_preferences.length > 0 && (
        <div className="luxury-card p-5 lg:col-span-2">
          <h3 className="font-display text-xl font-semibold text-[#3A3127]">
            Culinary Preference Forecast
          </h3>
          <p className="mb-3 text-xs text-[#6B5D4D]">Headcount breakdown for catering coordination</p>
          <div className="grid gap-3 sm:grid-cols-2 md:grid-cols-4">
            {charts.food_preferences.map((fp, i) => (
              <div
                key={fp.name}
                className="flex items-center justify-between rounded-2xl border border-[#EFE9DD] bg-[#FBF9F5] px-4 py-3"
              >
                <div className="flex items-center gap-2.5">
                  <span
                    className="h-3 w-3 rounded-full"
                    style={{ backgroundColor: FOOD_COLORS[i % FOOD_COLORS.length] }}
                  />
                  <span className="text-sm font-medium text-[#3A3127]">{fp.name}</span>
                </div>
                <span className="font-display text-2xl font-semibold text-[#3A3127]">{fp.value}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
