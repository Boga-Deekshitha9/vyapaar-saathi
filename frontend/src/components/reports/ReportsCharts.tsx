'use client';

import React from 'react';
import {
  BarChart,
  Bar,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
  Cell,
} from 'recharts';
import { formatINR } from '@/lib/formatters';

export interface SalesProfitPoint {
  label: string;
  sales: number;
  profit: number;
}

export interface ExpenseBreakdownPoint {
  category: string;
  amount: number;
}

const EXPENSE_COLORS = [
  '#164E4A',
  '#23766D',
  '#E6A23C',
  '#36845B',
  '#D99A38',
  '#718078',
  '#C85B52',
];

export function SalesProfitTrendChart({ data }: { data: SalesProfitPoint[] }) {
  return (
    <div className="h-72 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 10, right: 16, left: 0, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#E7E9E3" vertical={false} />
          <XAxis
            dataKey="label"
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
              name === 'sales' ? 'Sales Revenue' : 'Est. Gross Profit',
            ]}
          />
          <Legend
            wrapperStyle={{ fontSize: '12px' }}
            formatter={(val) =>
              val === 'sales' ? 'Sales Revenue' : 'Est. Gross Profit'
            }
          />
          <Line
            type="monotone"
            dataKey="sales"
            stroke="#164E4A"
            strokeWidth={2.5}
            dot={{ r: 3.5, fill: '#164E4A' }}
          />
          <Line
            type="monotone"
            dataKey="profit"
            stroke="#36845B"
            strokeWidth={2.5}
            dot={{ r: 3.5, fill: '#36845B' }}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

export function ExpenseCategoryChart({
  data,
}: {
  data: ExpenseBreakdownPoint[];
}) {
  return (
    <div className="h-72 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart
          data={data}
          layout="vertical"
          margin={{ top: 8, right: 20, left: 20, bottom: 0 }}
        >
          <CartesianGrid strokeDasharray="3 3" stroke="#E7E9E3" horizontal={false} />
          <XAxis
            type="number"
            tick={{ fontSize: 11, fill: '#718078' }}
            axisLine={false}
            tickLine={false}
            tickFormatter={(v) => `₹${Math.round(Number(v) / 1000)}k`}
          />
          <YAxis
            type="category"
            dataKey="category"
            width={105}
            tick={{ fontSize: 11, fill: '#20332F' }}
            axisLine={false}
            tickLine={false}
          />
          <Tooltip
            contentStyle={{
              backgroundColor: '#FFFFFF',
              borderColor: '#E7E9E3',
              borderRadius: '10px',
              fontSize: '12px',
              color: '#20332F',
            }}
            formatter={(value: number) => [formatINR(value), 'Expense Total']}
          />
          <Bar dataKey="amount" radius={[0, 4, 4, 0]} maxBarSize={22}>
            {data.map((_, index) => (
              <Cell
                key={index}
                fill={EXPENSE_COLORS[index % EXPENSE_COLORS.length]}
              />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
