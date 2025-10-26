"use client";

import React, { useState, useEffect } from 'react';
import { apiClient } from '@/lib/api';

interface ConsumptionTrend {
  date: string;
  total_consumption: number;
  avg_consumption: number;
  peak_consumption: number;
  customer_count: number;
}

interface ConsumptionTrendsData {
  trends: ConsumptionTrend[];
  period_days: number;
  total_customers: number;
  avg_daily_consumption: number;
  trend_direction: 'increasing' | 'decreasing' | 'stable';
  generated_at: string;
}

interface ConsumptionTrendsChartProps {
  days?: number;
}

export default function ConsumptionTrendsChart({ days = 30 }: ConsumptionTrendsChartProps) {
  const [trendsData, setTrendsData] = useState<ConsumptionTrendsData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    loadTrendsData();
  }, [days]);

  const loadTrendsData = async () => {
    try {
      setLoading(true);
      setError(null);

      const response = await apiClient.getConsumptionTrends(days);

      if (response.error) {
        setError(response.error);
      } else {
        setTrendsData(response.data as ConsumptionTrendsData);
      }
    } catch (err) {
      setError('Failed to load consumption trends');
      console.error('Consumption trends error:', err);
    } finally {
      setLoading(false);
    }
  };

  const formatDate = (dateString: string) => {
    return new Date(dateString).toLocaleDateString('en-US', {
      month: 'short',
      day: 'numeric'
    });
  };

  const getMaxValue = () => {
    if (!trendsData?.trends) return 100;
    return Math.max(...trendsData.trends.map(d => d.peak_consumption)) * 1.1;
  };

  const getTrendIcon = (direction: string) => {
    switch (direction) {
      case 'increasing':
        return '📈';
      case 'decreasing':
        return '📉';
      default:
        return '➡️';
    }
  };

  const getTrendColor = (direction: string) => {
    switch (direction) {
      case 'increasing':
        return 'text-green-600';
      case 'decreasing':
        return 'text-red-600';
      default:
        return 'text-blue-600';
    }
  };

  if (loading) {
    return (
      <div className="bg-white rounded-lg shadow p-6">
        <div className="animate-pulse">
          <div className="h-4 bg-gray-200 rounded w-1/4 mb-4"></div>
          <div className="h-64 bg-gray-200 rounded"></div>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-white rounded-lg shadow p-6">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">Consumption Trends</h3>
        <div className="text-center py-8">
          <div className="text-red-500 mb-2">⚠️ Error Loading Trends</div>
          <p className="text-gray-600 mb-4">{error}</p>
          <button
            onClick={loadTrendsData}
            className="px-4 py-2 bg-blue-600 text-white rounded hover:bg-blue-700"
          >
            Retry
          </button>
        </div>
      </div>
    );
  }

  if (!trendsData) {
    return (
      <div className="bg-white rounded-lg shadow p-6">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">Consumption Trends</h3>
        <div className="text-center py-8 text-gray-500">
          No trends data available
        </div>
      </div>
    );
  }

  const maxValue = getMaxValue();

  return (
    <div className="bg-white rounded-lg shadow p-6">
      <div className="flex justify-between items-start mb-6">
        <div>
          <h3 className="text-lg font-semibold text-gray-900">Consumption Trends</h3>
          <p className="text-sm text-gray-600">
            {days}-day analysis for {trendsData.total_customers.toLocaleString()} customers
          </p>
        </div>
        <div className="text-right">
          <div className={`text-lg ${getTrendColor(trendsData.trend_direction)}`}>
            {getTrendIcon(trendsData.trend_direction)} {trendsData.trend_direction}
          </div>
          <div className="text-xs text-gray-500 mt-1">
            Generated: {new Date(trendsData.generated_at).toLocaleString()}
          </div>
        </div>
      </div>

      {/* Summary Metrics */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
        <div className="text-center">
          <div className="text-2xl font-bold text-blue-600">
            {trendsData.avg_daily_consumption.toFixed(1)}
          </div>
          <div className="text-xs text-gray-500">Avg Daily kWh</div>
        </div>
        <div className="text-center">
          <div className="text-2xl font-bold text-green-600">
            {trendsData.total_customers.toLocaleString()}
          </div>
          <div className="text-xs text-gray-500">Total Customers</div>
        </div>
        <div className="text-center">
          <div className="text-2xl font-bold text-purple-600">
            {trendsData.trends.length}
          </div>
          <div className="text-xs text-gray-500">Data Points</div>
        </div>
        <div className="text-center">
          <div className="text-2xl font-bold text-orange-600">
            {days}
          </div>
          <div className="text-xs text-gray-500">Days Analyzed</div>
        </div>
      </div>

      {/* Trends Chart */}
      <div className="relative h-64 border rounded-lg bg-gray-50 p-4">
        <svg width="100%" height="100%" className="overflow-visible">
          {/* Grid lines */}
          {[0, 0.25, 0.5, 0.75, 1].map((ratio) => (
            <g key={ratio}>
              <line
                x1="0"
                y1={`${ratio * 100}%`}
                x2="100%"
                y2={`${ratio * 100}%`}
                stroke="#e5e7eb"
                strokeWidth="1"
              />
              <text
                x="0"
                y={`${ratio * 100}%`}
                dy="-4"
                fontSize="10"
                fill="#6b7280"
              >
                {(maxValue * (1 - ratio)).toFixed(0)}
              </text>
            </g>
          ))}

          {/* Total consumption line */}
          <path
            d={`M ${trendsData.trends.map((d, i) =>
              `${(i / (trendsData.trends.length - 1)) * 100},${((maxValue - d.total_consumption) / maxValue) * 100}`
            ).join(' L ')}`}
            fill="none"
            stroke="#3b82f6"
            strokeWidth="2"
          />

          {/* Average consumption line */}
          <path
            d={`M ${trendsData.trends.map((d, i) =>
              `${(i / (trendsData.trends.length - 1)) * 100},${((maxValue - d.avg_consumption) / maxValue) * 100}`
            ).join(' L ')}`}
            fill="none"
            stroke="#10b981"
            strokeWidth="2"
            strokeDasharray="5,5"
          />

          {/* Peak consumption line */}
          <path
            d={`M ${trendsData.trends.map((d, i) =>
              `${(i / (trendsData.trends.length - 1)) * 100},${((maxValue - d.peak_consumption) / maxValue) * 100}`
            ).join(' L ')}`}
            fill="none"
            stroke="#f59e0b"
            strokeWidth="1"
          />

          {/* Data points for total consumption */}
          {trendsData.trends.map((d, i) => (
            <circle
              key={`total-${i}`}
              cx={`${(i / (trendsData.trends.length - 1)) * 100}%`}
              cy={`${((maxValue - d.total_consumption) / maxValue) * 100}%`}
              r="3"
              fill="#3b82f6"
            >
              <title>
                {formatDate(d.date)}: Total {d.total_consumption.toFixed(1)} kWh
              </title>
            </circle>
          ))}
        </svg>

        {/* Time axis labels */}
        <div className="flex justify-between mt-2 text-xs text-gray-500">
          <span>{formatDate(trendsData.trends[0]?.date || '')}</span>
          <span>
            {formatDate(trendsData.trends[Math.floor(trendsData.trends.length / 2)]?.date || '')}
          </span>
          <span>
            {formatDate(trendsData.trends[trendsData.trends.length - 1]?.date || '')}
          </span>
        </div>
      </div>

      {/* Legend */}
      <div className="flex justify-center mt-4 space-x-6 text-sm">
        <div className="flex items-center">
          <div className="w-4 h-0.5 bg-blue-500 mr-2"></div>
          <span>Total Consumption</span>
        </div>
        <div className="flex items-center">
          <div className="w-4 h-0.5 bg-green-500 mr-2" style={{borderTop: '2px dashed'}}></div>
          <span>Average Consumption</span>
        </div>
        <div className="flex items-center">
          <div className="w-4 h-0.5 bg-yellow-500 mr-2"></div>
          <span>Peak Consumption</span>
        </div>
      </div>
    </div>
  );
}