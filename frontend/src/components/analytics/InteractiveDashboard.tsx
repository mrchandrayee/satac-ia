"use client";

import React, { useState, useEffect } from 'react';
import { apiClient } from '@/lib/api';

interface DashboardMetric {
  name: string;
  value: string;
  change: number;
  change_type: 'increase' | 'decrease' | 'stable';
  trend: number[];
}

interface DashboardData {
  time_range: string;
  metrics: DashboardMetric[];
  alerts_count: number;
  critical_alerts: number;
  system_status: 'healthy' | 'warning' | 'critical';
  generated_at: string;
}

interface InteractiveDashboardProps {
  timeRange?: string;
}

export default function InteractiveDashboard({ timeRange = '24h' }: InteractiveDashboardProps) {
  const [dashboardData, setDashboardData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedMetric, setSelectedMetric] = useState<DashboardMetric | null>(null);

  useEffect(() => {
    loadDashboardData();
  }, [timeRange]);

  const loadDashboardData = async () => {
    try {
      setLoading(true);
      setError(null);

      const response = await apiClient.getInteractiveDashboard(timeRange);

      if (response.error) {
        setError(response.error);
      } else {
        setDashboardData(response.data as DashboardData);
      }
    } catch (err) {
      setError('Failed to load dashboard data');
      console.error('Interactive dashboard error:', err);
    } finally {
      setLoading(false);
    }
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'healthy':
        return 'text-green-600 bg-green-100';
      case 'warning':
        return 'text-yellow-600 bg-yellow-100';
      case 'critical':
        return 'text-red-600 bg-red-100';
      default:
        return 'text-gray-600 bg-gray-100';
    }
  };

  const getChangeColor = (change: number, type: string) => {
    if (type === 'increase') return change > 0 ? 'text-green-600' : 'text-red-600';
    if (type === 'decrease') return change < 0 ? 'text-green-600' : 'text-red-600';
    return 'text-gray-600';
  };

  const getChangeIcon = (change: number, type: string) => {
    if (type === 'increase') return change > 0 ? '↗️' : '↘️';
    if (type === 'decrease') return change < 0 ? '↘️' : '↗️';
    return '→';
  };

  const getMaxTrendValue = (trend: number[]) => {
    return Math.max(...trend) * 1.1;
  };

  if (loading) {
    return (
      <div className="bg-white rounded-lg shadow p-6">
        <div className="animate-pulse">
          <div className="h-4 bg-gray-200 rounded w-1/4 mb-4"></div>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
            {[1, 2, 3, 4].map((i) => (
              <div key={i} className="h-24 bg-gray-200 rounded"></div>
            ))}
          </div>
          <div className="h-64 bg-gray-200 rounded"></div>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-white rounded-lg shadow p-6">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">Interactive Dashboard</h3>
        <div className="text-center py-8">
          <div className="text-red-500 mb-2">⚠️ Error Loading Dashboard</div>
          <p className="text-gray-600 mb-4">{error}</p>
          <button
            onClick={loadDashboardData}
            className="px-4 py-2 bg-blue-600 text-white rounded hover:bg-blue-700"
          >
            Retry
          </button>
        </div>
      </div>
    );
  }

  if (!dashboardData) {
    return (
      <div className="bg-white rounded-lg shadow p-6">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">Interactive Dashboard</h3>
        <div className="text-center py-8 text-gray-500">
          No dashboard data available
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="bg-white rounded-lg shadow p-6">
        <div className="flex justify-between items-start">
          <div>
            <h3 className="text-lg font-semibold text-gray-900">Interactive Dashboard</h3>
            <p className="text-sm text-gray-600">
              Real-time metrics and drill-down capabilities for {timeRange}
            </p>
          </div>
          <div className="text-right">
            <div className={`inline-flex px-3 py-1 rounded-full text-sm font-medium ${getStatusColor(dashboardData.system_status)}`}>
              {dashboardData.system_status.toUpperCase()}
            </div>
            <div className="text-xs text-gray-500 mt-1">
              Updated: {new Date(dashboardData.generated_at).toLocaleString()}
            </div>
          </div>
        </div>

        {/* Alert Summary */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mt-6">
          <div className="text-center p-4 bg-blue-50 rounded-lg">
            <div className="text-2xl font-bold text-blue-600">
              {dashboardData.alerts_count}
            </div>
            <div className="text-sm text-blue-800">Total Alerts</div>
          </div>
          <div className="text-center p-4 bg-red-50 rounded-lg">
            <div className="text-2xl font-bold text-red-600">
              {dashboardData.critical_alerts}
            </div>
            <div className="text-sm text-red-800">Critical Alerts</div>
          </div>
          <div className="text-center p-4 bg-green-50 rounded-lg">
            <div className="text-2xl font-bold text-green-600">
              {dashboardData.alerts_count - dashboardData.critical_alerts}
            </div>
            <div className="text-sm text-green-800">Non-Critical</div>
          </div>
        </div>
      </div>

      {/* Metrics Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
        {dashboardData.metrics.map((metric, index) => (
          <div
            key={index}
            className="bg-white rounded-lg shadow p-6 cursor-pointer hover:shadow-lg transition-shadow"
            onClick={() => setSelectedMetric(metric)}
          >
            <div className="flex justify-between items-start mb-4">
              <div>
                <h4 className="text-sm font-medium text-gray-600">{metric.name}</h4>
                <div className="text-2xl font-bold text-gray-900 mt-1">{metric.value}</div>
              </div>
              <div className={`text-lg ${getChangeColor(metric.change, metric.change_type)}`}>
                {getChangeIcon(metric.change, metric.change_type)}
              </div>
            </div>

            {/* Mini Trend Chart */}
            <div className="relative h-16">
              <svg width="100%" height="100%" className="overflow-visible">
                {metric.trend.length > 1 && (
                  <path
                    d={`M ${metric.trend.map((value, i) => {
                      const maxValue = getMaxTrendValue(metric.trend);
                      const x = (i / (metric.trend.length - 1)) * 100;
                      const y = ((maxValue - value) / maxValue) * 100;
                      return `${x},${y}`;
                    }).join(' L ')}`}
                    fill="none"
                    stroke="#3b82f6"
                    strokeWidth="2"
                  />
                )}
              </svg>
            </div>

            {/* Change Indicator */}
            <div className="flex justify-between items-center mt-2">
              <span className={`text-sm font-medium ${getChangeColor(metric.change, metric.change_type)}`}>
                {metric.change > 0 ? '+' : ''}{metric.change.toFixed(1)}%
              </span>
              <span className="text-xs text-gray-500">
                {metric.change_type}
              </span>
            </div>
          </div>
        ))}
      </div>

      {/* Detailed Metric View */}
      {selectedMetric && (
        <div className="bg-white rounded-lg shadow p-6">
          <div className="flex justify-between items-start mb-6">
            <div>
              <h4 className="text-lg font-semibold text-gray-900">{selectedMetric.name} - Detailed View</h4>
              <p className="text-sm text-gray-600">Trend analysis and historical data</p>
            </div>
            <button
              onClick={() => setSelectedMetric(null)}
              className="text-gray-400 hover:text-gray-600"
            >
              ✕
            </button>
          </div>

          {/* Large Trend Chart */}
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
                </g>
              ))}

              {/* Trend line */}
              {selectedMetric.trend.length > 1 && (
                <path
                  d={`M ${selectedMetric.trend.map((value, i) => {
                    const maxValue = getMaxTrendValue(selectedMetric.trend);
                    const x = (i / (selectedMetric.trend.length - 1)) * 100;
                    const y = ((maxValue - value) / maxValue) * 100;
                    return `${x},${y}`;
                  }).join(' L ')}`}
                  fill="none"
                  stroke="#3b82f6"
                  strokeWidth="3"
                />
              )}

              {/* Fill area */}
              {selectedMetric.trend.length > 1 && (
                <path
                  d={`M ${selectedMetric.trend.map((value, i) => {
                    const maxValue = getMaxTrendValue(selectedMetric.trend);
                    const x = (i / (selectedMetric.trend.length - 1)) * 100;
                    const y = ((maxValue - value) / maxValue) * 100;
                    return `${x},${y}`;
                  }).join(' L ')} L 100,100 L 0,100 Z`}
                  fill="rgba(59, 130, 246, 0.1)"
                  stroke="none"
                />
              )}

              {/* Data points */}
              {selectedMetric.trend.map((value, i) => {
                const maxValue = getMaxTrendValue(selectedMetric.trend);
                const x = (i / (selectedMetric.trend.length - 1)) * 100;
                const y = ((maxValue - value) / maxValue) * 100;

                return (
                  <circle
                    key={i}
                    cx={`${x}%`}
                    cy={`${y}%`}
                    r="4"
                    fill="#3b82f6"
                    className="hover:r-6 cursor-pointer"
                  >
                    <title>Value: {value.toFixed(2)}</title>
                  </circle>
                );
              })}
            </svg>

            {/* Y-axis labels */}
            <div className="absolute left-0 top-0 h-full flex flex-col justify-between text-xs text-gray-500 -ml-8">
              <span>{getMaxTrendValue(selectedMetric.trend).toFixed(1)}</span>
              <span>{(getMaxTrendValue(selectedMetric.trend) * 0.5).toFixed(1)}</span>
              <span>0</span>
            </div>
          </div>

          {/* Statistics */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mt-6">
            <div className="text-center">
              <div className="text-lg font-bold text-blue-600">
                {Math.max(...selectedMetric.trend).toFixed(2)}
              </div>
              <div className="text-xs text-gray-500">Peak Value</div>
            </div>
            <div className="text-center">
              <div className="text-lg font-bold text-green-600">
                {(selectedMetric.trend.reduce((a, b) => a + b, 0) / selectedMetric.trend.length).toFixed(2)}
              </div>
              <div className="text-xs text-gray-500">Average</div>
            </div>
            <div className="text-center">
              <div className="text-lg font-bold text-purple-600">
                {Math.min(...selectedMetric.trend).toFixed(2)}
              </div>
              <div className="text-xs text-gray-500">Minimum</div>
            </div>
            <div className="text-center">
              <div className={`text-lg font-bold ${getChangeColor(selectedMetric.change, selectedMetric.change_type)}`}>
                {selectedMetric.change > 0 ? '+' : ''}{selectedMetric.change.toFixed(1)}%
              </div>
              <div className="text-xs text-gray-500">Change</div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}