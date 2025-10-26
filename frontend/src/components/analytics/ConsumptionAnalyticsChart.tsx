"use client";

import React, { useState, useEffect } from 'react';
import { apiClient } from '@/lib/api';

interface ConsumptionMetric {
  timestamp: string;
  total_consumption_kwh: number;
  average_consumption_kwh: number;
  peak_demand_kw: number;
  customer_count: number;
  data_completeness: number;
}

interface ConsumptionAnalyticsData {
  metrics: ConsumptionMetric[];
  time_range: string;
  total_consumption: number;
  average_consumption: number;
  peak_demand: number;
  data_completeness_avg: number;
  generated_at: string;
}

interface ConsumptionAnalyticsChartProps {
  timeRange?: string;
}

export default function ConsumptionAnalyticsChart({ timeRange = '24h' }: ConsumptionAnalyticsChartProps) {
  const [consumptionData, setConsumptionData] = useState<ConsumptionAnalyticsData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    loadConsumptionData();
  }, [timeRange]);

  const loadConsumptionData = async () => {
    try {
      setLoading(true);
      setError(null);

      const response = await apiClient.getConsumptionAnalytics(timeRange);

      if (response.error) {
        setError(response.error);
      } else {
        setConsumptionData(response.data as ConsumptionAnalyticsData);
      }
    } catch (err) {
      setError('Failed to load consumption analytics');
      console.error('Consumption analytics error:', err);
    } finally {
      setLoading(false);
    }
  };

  const formatTimestamp = (timestamp: string) => {
    return new Date(timestamp).toLocaleString('en-US', {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    });
  };

  const getMaxConsumption = () => {
    if (!consumptionData?.metrics) return 100;
    return Math.max(...consumptionData.metrics.map(d => d.total_consumption_kwh)) * 1.1;
  };

  const getMaxDemand = () => {
    if (!consumptionData?.metrics) return 100;
    return Math.max(...consumptionData.metrics.map(d => d.peak_demand_kw)) * 1.1;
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
        <h3 className="text-lg font-semibold text-gray-900 mb-4">Consumption Analytics</h3>
        <div className="text-center py-8">
          <div className="text-red-500 mb-2">⚠️ Error Loading Consumption Data</div>
          <p className="text-gray-600 mb-4">{error}</p>
          <button
            onClick={loadConsumptionData}
            className="px-4 py-2 bg-blue-600 text-white rounded hover:bg-blue-700"
          >
            Retry
          </button>
        </div>
      </div>
    );
  }

  if (!consumptionData) {
    return (
      <div className="bg-white rounded-lg shadow p-6">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">Consumption Analytics</h3>
        <div className="text-center py-8 text-gray-500">
          No consumption data available
        </div>
      </div>
    );
  }

  const maxConsumption = getMaxConsumption();
  const maxDemand = getMaxDemand();

  return (
    <div className="bg-white rounded-lg shadow p-6">
      <div className="flex justify-between items-start mb-6">
        <div>
          <h3 className="text-lg font-semibold text-gray-900">Consumption Analytics</h3>
          <p className="text-sm text-gray-600">
            {timeRange} consumption patterns and demand analysis
          </p>
        </div>
        <div className="text-right">
          <div className="text-sm text-gray-500">Generated</div>
          <div className="text-sm font-medium">
            {new Date(consumptionData.generated_at).toLocaleString()}
          </div>
        </div>
      </div>

      {/* Summary Metrics */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
        <div className="text-center">
          <div className="text-2xl font-bold text-blue-600">
            {consumptionData.total_consumption.toLocaleString()}
          </div>
          <div className="text-xs text-gray-500">Total kWh</div>
        </div>
        <div className="text-center">
          <div className="text-2xl font-bold text-green-600">
            {consumptionData.average_consumption.toFixed(1)}
          </div>
          <div className="text-xs text-gray-500">Avg kWh</div>
        </div>
        <div className="text-center">
          <div className="text-2xl font-bold text-red-600">
            {consumptionData.peak_demand.toFixed(1)}
          </div>
          <div className="text-xs text-gray-500">Peak kW</div>
        </div>
        <div className="text-center">
          <div className="text-2xl font-bold text-purple-600">
            {consumptionData.data_completeness_avg.toFixed(1)}%
          </div>
          <div className="text-xs text-gray-500">Data Quality</div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Consumption Over Time */}
        <div>
          <h4 className="text-md font-semibold text-gray-800 mb-4">Consumption Trends</h4>
          <div className="relative h-48 border rounded-lg bg-gray-50 p-4">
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
                    {(maxConsumption * (1 - ratio)).toFixed(0)}
                  </text>
                </g>
              ))}

              {/* Total consumption line */}
              <path
                d={`M ${consumptionData.metrics.map((d, i) =>
                  `${(i / (consumptionData.metrics.length - 1)) * 100},${((maxConsumption - d.total_consumption_kwh) / maxConsumption) * 100}`
                ).join(' L ')}`}
                fill="none"
                stroke="#3b82f6"
                strokeWidth="2"
              />

              {/* Average consumption line */}
              <path
                d={`M ${consumptionData.metrics.map((d, i) =>
                  `${(i / (consumptionData.metrics.length - 1)) * 100},${((maxConsumption - d.average_consumption_kwh) / maxConsumption) * 100}`
                ).join(' L ')}`}
                fill="none"
                stroke="#10b981"
                strokeWidth="2"
                strokeDasharray="5,5"
              />

              {/* Data points */}
              {consumptionData.metrics.map((d, i) => (
                <circle
                  key={i}
                  cx={`${(i / (consumptionData.metrics.length - 1)) * 100}%`}
                  cy={`${((maxConsumption - d.total_consumption_kwh) / maxConsumption) * 100}%`}
                  r="2"
                  fill="#3b82f6"
                >
                  <title>
                    {formatTimestamp(d.timestamp)}: {d.total_consumption_kwh.toFixed(1)} kWh total
                  </title>
                </circle>
              ))}
            </svg>
          </div>

          {/* Legend */}
          <div className="flex justify-center mt-2 space-x-4 text-sm">
            <div className="flex items-center">
              <div className="w-4 h-0.5 bg-blue-500 mr-2"></div>
              <span>Total</span>
            </div>
            <div className="flex items-center">
              <div className="w-4 h-0.5 bg-green-500 mr-2" style={{borderTop: '2px dashed'}}></div>
              <span>Average</span>
            </div>
          </div>
        </div>

        {/* Peak Demand */}
        <div>
          <h4 className="text-md font-semibold text-gray-800 mb-4">Peak Demand Analysis</h4>
          <div className="relative h-48 border rounded-lg bg-gray-50 p-4">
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
                    {(maxDemand * (1 - ratio)).toFixed(0)}
                  </text>
                </g>
              ))}

              {/* Peak demand line */}
              <path
                d={`M ${consumptionData.metrics.map((d, i) =>
                  `${(i / (consumptionData.metrics.length - 1)) * 100},${((maxDemand - d.peak_demand_kw) / maxDemand) * 100}`
                ).join(' L ')}`}
                fill="none"
                stroke="#ef4444"
                strokeWidth="2"
              />

              {/* Fill area for demand */}
              <path
                d={`M ${consumptionData.metrics.map((d, i) =>
                  `${(i / (consumptionData.metrics.length - 1)) * 100},100`
                ).join(' L ')} L ${consumptionData.metrics.slice().reverse().map((d, i) =>
                  `${((consumptionData.metrics.length - 1 - i) / (consumptionData.metrics.length - 1)) * 100},${((maxDemand - d.peak_demand_kw) / maxDemand) * 100}`
                ).join(' L ')} Z`}
                fill="rgba(239, 68, 68, 0.1)"
                stroke="none"
              />

              {/* Data points */}
              {consumptionData.metrics.map((d, i) => (
                <circle
                  key={i}
                  cx={`${(i / (consumptionData.metrics.length - 1)) * 100}%`}
                  cy={`${((maxDemand - d.peak_demand_kw) / maxDemand) * 100}%`}
                  r="2"
                  fill="#ef4444"
                >
                  <title>
                    {formatTimestamp(d.timestamp)}: {d.peak_demand_kw.toFixed(1)} kW peak
                  </title>
                </circle>
              ))}
            </svg>
          </div>

          {/* Legend */}
          <div className="flex justify-center mt-2 space-x-4 text-sm">
            <div className="flex items-center">
              <div className="w-4 h-0.5 bg-red-500 mr-2"></div>
              <span>Peak Demand</span>
            </div>
          </div>
        </div>
      </div>

      {/* Data Quality Indicators */}
      <div className="mt-6">
        <h4 className="text-md font-semibold text-gray-800 mb-4">Data Quality Overview</h4>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="text-center p-4 bg-green-50 rounded-lg">
            <div className="text-lg font-bold text-green-600">
              {consumptionData.metrics.filter(m => m.data_completeness >= 95).length}
            </div>
            <div className="text-sm text-green-800">High Quality Periods</div>
            <div className="text-xs text-gray-500">≥95% completeness</div>
          </div>
          <div className="text-center p-4 bg-blue-50 rounded-lg">
            <div className="text-lg font-bold text-blue-600">
              {consumptionData.metrics.reduce((sum, m) => sum + m.customer_count, 0) / consumptionData.metrics.length}
            </div>
            <div className="text-sm text-blue-800">Avg Customers</div>
            <div className="text-xs text-gray-500">Per time period</div>
          </div>
          <div className="text-center p-4 bg-purple-50 rounded-lg">
            <div className="text-lg font-bold text-purple-600">
              {consumptionData.data_completeness_avg.toFixed(1)}%
            </div>
            <div className="text-sm text-purple-800">Overall Completeness</div>
            <div className="text-xs text-gray-500">Data availability</div>
          </div>
        </div>
      </div>
    </div>
  );
}