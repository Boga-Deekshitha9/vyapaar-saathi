'use client';

import React from 'react';
import {
  AreaChart,
  Area,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from 'recharts';
import { formatINR } from '@/lib/formatters';

export interface DailySeriesPoint {
  dateLabel: string;
  sales: number;
  expenses: number;
  profit: number;
}

export function SalesOverviewChart({ data }: { data: DailySeriesPoint[] }) {
  return (
    <div className="h-64 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
          <defs>
            <linearGradient id="salesFill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#164E4A" stopOpacity={0.22} />
              <stop offset="95%" stopColor="#164E4A" stopOpacity={0.01} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="#E7E9E3" vertical={false} />
          <XAxis
            dataKey="dateLabel"
            tick={{ fontSize: 11, fill: '#718078' }}
            axisLine={false}
            tickLine={false}
          />
          <YAxis
            tick={{ fontSize: 11, fill: '#718078' }}
            axisLine={false}
            tickLine={false}
            tickFormatter={(v) => `₹${Math.round(Number(v) / 1000)}k`}
          />
          <Tooltip
            contentStyle={{
              backgroundColor: '#FFFFFF',
              borderColor: '#E7E9E3',
              borderRadius: '10px',
              fontSize: '12px',
              color: '#20332F',
            }}
            formatter={(value: number) => [formatINR(value), 'Sales Revenue']}
          />
          <Area
            type="monotone"
            dataKey="sales"
            stroke="#164E4A"
            strokeWidth={2.5}
            fill="url(#salesFill)"
            activeDot={{ r: 5, fill: '#E6A23C', stroke: '#164E4A', strokeWidth: 2 }}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

export function RevenueExpenseChart({ data }: { data: DailySeriesPoint[] }) {
  return (
    <div className="h-64 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#E7E9E3" vertical={false} />
          <XAxis
            dataKey="dateLabel"
            tick={{ fontSize: 11, fill: '#718078' }}
            axisLine={false}
            tickLine={false}
          />
          <YAxis
            tick={{ fontSize: 11, fill: '#718078' }}
            axisLine={false}
            tickLine={false}
            tickFormatter={(v) => `₹${Math.round(Number(v) / 1000)}k`}
          />
          <Tooltip
            contentStyle={{
              backgroundColor: '#FFFFFF',
              borderColor: '#E7E9E3',
              borderRadius: '10px',
              fontSize: '12px',
              color: '#20332F',
            }}
            formatter={(value: number, name: string) => [
              formatINR(value),
              name === 'sales' ? 'Revenue' : 'Expenses',
            ]}
          />
          <Legend
            wrapperStyle={{ fontSize: '12px' }}
            formatter={(value) => (value === 'sales' ? 'Revenue' : 'Expenses')}
          />
          <Bar dataKey="sales" fill="#164E4A" radius={[4, 4, 0, 0]} maxBarSize={26} />
          <Bar dataKey="expenses" fill="#E6A23C" radius={[4, 4, 0, 0]} maxBarSize={26} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
