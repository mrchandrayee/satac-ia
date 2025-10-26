"use client";

import React, { useState, useEffect } from 'react';
import { apiClient } from '@/lib/api';

interface NetworkMetric {
  timestamp: string;
  active_connections: number;
  total_connections: number;
  data_transmission_rate: number;
  latency_ms: number;
  packet_loss_percentage: number;
  uptime_percentage: number;
}

interface NetworkAnalyticsData {
  metrics: NetworkMetric[];
  time_range: string;
  average_uptime: number;
  average_latency: number;
  total_data_transmitted_gb: number;
  peak_connections: number;
  generated_at: string;
}

interface NetworkAnalyticsChartProps {
  timeRange?: string;
}

export default function NetworkAnalyticsChart({ timeRange = '24h' }: NetworkAnalyticsChartProps) {
  const [networkData, setNetworkData] = useState<NetworkAnalyticsData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    loadNetworkData();
  }, [timeRange]);

  const loadNetworkData = async () => {
    try {
      setLoading(true);
      setError(null);

      const response = await apiClient.getNetworkAnalytics(timeRange);

      if (response.error) {
        setError(response.error);
      } else {
        setNetworkData(response.data as NetworkAnalyticsData);
      }
    } catch (err) {
      setError('Failed to load network analytics');
      console.error('Network analytics error:', err);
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

  const getMaxConnections = () => {
    if (!networkData?.metrics) return 100;
    return Math.max(...networkData.metrics.map(d => d.total_connections)) * 1.1;
  };

  const getMaxLatency = () => {
    if (!networkData?.metrics) return 100;
    return Math.max(...networkData.metrics.map(d => d.latency_ms)) * 1.1;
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
        <h3 className="text-lg font-semibold text-gray-900 mb-4">Network Analytics</h3>
        <div className="text-center py-8">
          <div className="text-red-500 mb-2">⚠️ Error Loading Network Data</div>
          <p className="text-gray-600 mb-4">{error}</p>
          <button
            onClick={loadNetworkData}
            className="px-4 py-2 bg-blue-600 text-white rounded hover:bg-blue-700"
          >
            Retry
          </button>
        </div>
      </div>
    );
  }

  if (!networkData) {
    return (
      <div className="bg-white rounded-lg shadow p-6">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">Network Analytics</h3>
        <div className="text-center py-8 text-gray-500">
          No network data available
        </div>
      </div>
    );
  }

  const maxConnections = getMaxConnections();
  const maxLatency = getMaxLatency();

  return (
    <div className="bg-white rounded-lg shadow p-6">
      <div className="flex justify-between items-start mb-6">
        <div>
          <h3 className="text-lg font-semibold text-gray-900">Network Analytics</h3>
          <p className="text-sm text-gray-600">
            {timeRange} network performance metrics
          </p>
        </div>
        <div className="text-right">
          <div className="text-sm text-gray-500">Generated</div>
          <div className="text-sm font-medium">
            {new Date(networkData.generated_at).toLocaleString()}
          </div>
        </div>
      </div>

      {/* Summary Metrics */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
        <div className="text-center">
          <div className="text-2xl font-bold text-green-600">
            {networkData.average_uptime.toFixed(1)}%
          </div>
          <div className="text-xs text-gray-500">Avg Uptime</div>
        </div>
        <div className="text-center">
          <div className="text-2xl font-bold text-blue-600">
            {networkData.average_latency.toFixed(1)}ms
          </div>
          <div className="text-xs text-gray-500">Avg Latency</div>
        </div>
        <div className="text-center">
          <div className="text-2xl font-bold text-purple-600">
            {networkData.peak_connections}
          </div>
          <div className="text-xs text-gray-500">Peak Connections</div>
        </div>
        <div className="text-center">
          <div className="text-2xl font-bold text-orange-600">
            {networkData.total_data_transmitted_gb.toFixed(1)}GB
          </div>
          <div className="text-xs text-gray-500">Data Transmitted</div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Connections Chart */}
        <div>
          <h4 className="text-md font-semibold text-gray-800 mb-4">Network Connections</h4>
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
                    {(maxConnections * (1 - ratio)).toFixed(0)}
                  </text>
                </g>
              ))}

              {/* Active connections line */}
              <path
                d={`M ${networkData.metrics.map((d, i) =>
                  `${(i / (networkData.metrics.length - 1)) * 100},${((maxConnections - d.active_connections) / maxConnections) * 100}`
                ).join(' L ')}`}
                fill="none"
                stroke="#10b981"
                strokeWidth="2"
              />

              {/* Total connections line */}
              <path
                d={`M ${networkData.metrics.map((d, i) =>
                  `${(i / (networkData.metrics.length - 1)) * 100},${((maxConnections - d.total_connections) / maxConnections) * 100}`
                ).join(' L ')}`}
                fill="none"
                stroke="#3b82f6"
                strokeWidth="2"
                strokeDasharray="5,5"
              />

              {/* Data points */}
              {networkData.metrics.map((d, i) => (
                <circle
                  key={i}
                  cx={`${(i / (networkData.metrics.length - 1)) * 100}%`}
                  cy={`${((maxConnections - d.active_connections) / maxConnections) * 100}%`}
                  r="2"
                  fill="#10b981"
                >
                  <title>
                    {formatTimestamp(d.timestamp)}: {d.active_connections} active / {d.total_connections} total
                  </title>
                </circle>
              ))}
            </svg>
          </div>

          {/* Legend */}
          <div className="flex justify-center mt-2 space-x-4 text-sm">
            <div className="flex items-center">
              <div className="w-4 h-0.5 bg-green-500 mr-2"></div>
              <span>Active</span>
            </div>
            <div className="flex items-center">
              <div className="w-4 h-0.5 bg-blue-500 mr-2" style={{borderTop: '2px dashed'}}></div>
              <span>Total</span>
            </div>
          </div>
        </div>

        {/* Latency and Performance Chart */}
        <div>
          <h4 className="text-md font-semibold text-gray-800 mb-4">Latency & Performance</h4>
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
                    {(maxLatency * (1 - ratio)).toFixed(0)}ms
                  </text>
                </g>
              ))}

              {/* Latency line */}
              <path
                d={`M ${networkData.metrics.map((d, i) =>
                  `${(i / (networkData.metrics.length - 1)) * 100},${((maxLatency - d.latency_ms) / maxLatency) * 100}`
                ).join(' L ')}`}
                fill="none"
                stroke="#f59e0b"
                strokeWidth="2"
              />

              {/* Uptime area */}
              <path
                d={`M ${networkData.metrics.map((d, i) =>
                  `${(i / (networkData.metrics.length - 1)) * 100},100`
                ).join(' L ')} L ${networkData.metrics.slice().reverse().map((d, i) =>
                  `${((networkData.metrics.length - 1 - i) / (networkData.metrics.length - 1)) * 100},${((100 - d.uptime_percentage) / 100) * 100}`
                ).join(' L ')} Z`}
                fill="rgba(16, 185, 129, 0.1)"
                stroke="none"
              />

              {/* Data points */}
              {networkData.metrics.map((d, i) => (
                <circle
                  key={i}
                  cx={`${(i / (networkData.metrics.length - 1)) * 100}%`}
                  cy={`${((maxLatency - d.latency_ms) / maxLatency) * 100}%`}
                  r="2"
                  fill="#f59e0b"
                >
                  <title>
                    {formatTimestamp(d.timestamp)}: {d.latency_ms}ms latency, {d.uptime_percentage}% uptime
                  </title>
                </circle>
              ))}
            </svg>
          </div>

          {/* Legend */}
          <div className="flex justify-center mt-2 space-x-4 text-sm">
            <div className="flex items-center">
              <div className="w-4 h-0.5 bg-yellow-500 mr-2"></div>
              <span>Latency</span>
            </div>
            <div className="flex items-center">
              <div className="w-4 h-2 bg-green-100 border border-green-200 mr-2"></div>
              <span>Uptime</span>
            </div>
          </div>
        </div>
      </div>

      {/* Performance Indicators */}
      <div className="mt-6 grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="text-center p-4 bg-green-50 rounded-lg">
          <div className="text-lg font-bold text-green-600">
            {networkData.metrics.filter(m => m.uptime_percentage >= 99.9).length}
          </div>
          <div className="text-sm text-green-800">High Uptime Periods</div>
          <div className="text-xs text-gray-500">≥99.9% uptime</div>
        </div>
        <div className="text-center p-4 bg-blue-50 rounded-lg">
          <div className="text-lg font-bold text-blue-600">
            {networkData.metrics.filter(m => m.latency_ms <= 50).length}
          </div>
          <div className="text-sm text-blue-800">Low Latency Periods</div>
          <div className="text-xs text-gray-500">≤50ms latency</div>
        </div>
        <div className="text-center p-4 bg-purple-50 rounded-lg">
          <div className="text-lg font-bold text-purple-600">
            {networkData.metrics.filter(m => m.packet_loss_percentage === 0).length}
          </div>
          <div className="text-sm text-purple-800">Zero Packet Loss</div>
          <div className="text-xs text-gray-500">Perfect transmission</div>
        </div>
      </div>
    </div>
  );
}