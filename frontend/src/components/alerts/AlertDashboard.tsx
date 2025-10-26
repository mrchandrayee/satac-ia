"use client";

import { useState, useEffect } from 'react';
import { AlertDashboardSummary } from '@/types';
import { apiClient } from '@/lib/api';
import {
  ExclamationTriangleIcon,
  ClockIcon,
  CheckCircleIcon,
  XCircleIcon,
  ChartBarIcon
} from '@heroicons/react/24/outline';

interface AlertDashboardProps {
  timeRange?: string;
}

export default function AlertDashboard({ timeRange = '24h' }: AlertDashboardProps) {
  const [summary, setSummary] = useState<AlertDashboardSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchSummary();
  }, [timeRange]);

  const fetchSummary = async () => {
    try {
      setLoading(true);
      const response = await apiClient.getAlertDashboardSummary(timeRange);
      if (response.data) {
        setSummary(response.data as AlertDashboardSummary);
      } else {
        setError(response.error || 'Failed to fetch dashboard summary');
      }
    } catch (err) {
      setError('Failed to fetch dashboard summary');
    } finally {
      setLoading(false);
    }
  };

  if (loading) {
    return (
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-8">
        {[...Array(4)].map((_, i) => (
          <div key={i} className="bg-white p-6 rounded-lg shadow animate-pulse">
            <div className="h-4 bg-gray-200 rounded w-3/4 mb-2"></div>
            <div className="h-8 bg-gray-200 rounded w-1/2"></div>
          </div>
        ))}
      </div>
    );
  }

  if (error || !summary) {
    return (
      <div className="bg-red-50 border border-red-200 rounded-md p-4 mb-8">
        <p className="text-red-800">{error || 'Failed to load dashboard data'}</p>
        <button
          onClick={fetchSummary}
          className="mt-2 px-4 py-2 bg-red-600 text-white rounded-md hover:bg-red-700"
        >
          Retry
        </button>
      </div>
    );
  }

  const stats = [
    {
      name: 'Total Alerts',
      value: summary.total_alerts,
      icon: ChartBarIcon,
      color: 'text-blue-600',
      bgColor: 'bg-blue-100',
    },
    {
      name: 'Open Alerts',
      value: summary.open_alerts,
      icon: ExclamationTriangleIcon,
      color: 'text-yellow-600',
      bgColor: 'bg-yellow-100',
    },
    {
      name: 'Critical Alerts',
      value: summary.critical_alerts,
      icon: XCircleIcon,
      color: 'text-red-600',
      bgColor: 'bg-red-100',
    },
    {
      name: 'Resolved Today',
      value: summary.recent_alerts.filter(a => a.status === 'resolved').length,
      icon: CheckCircleIcon,
      color: 'text-green-600',
      bgColor: 'bg-green-100',
    },
  ];

  return (
    <div className="space-y-6">
      {/* Stats Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        {stats.map((stat) => (
          <div key={stat.name} className="bg-white p-6 rounded-lg shadow">
            <div className="flex items-center">
              <div className={`p-2 rounded-lg ${stat.bgColor}`}>
                <stat.icon className={`h-6 w-6 ${stat.color}`} />
              </div>
              <div className="ml-4">
                <p className="text-sm font-medium text-gray-600">{stat.name}</p>
                <p className="text-2xl font-semibold text-gray-900">{stat.value}</p>
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Alert Type Distribution */}
      <div className="bg-white p-6 rounded-lg shadow">
        <h3 className="text-lg font-medium text-gray-900 mb-4">Alert Types</h3>
        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-4">
          {Object.entries(summary.alerts_by_type).map(([type, count]) => (
            <div key={type} className="text-center">
              <div className="text-2xl font-bold text-gray-900">{count}</div>
              <div className="text-sm text-gray-600 capitalize">{type.replace('_', ' ')}</div>
            </div>
          ))}
        </div>
      </div>

      {/* Severity Distribution */}
      <div className="bg-white p-6 rounded-lg shadow">
        <h3 className="text-lg font-medium text-gray-900 mb-4">Alert Severity</h3>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          {Object.entries(summary.alerts_by_severity).map(([severity, count]) => {
            const colors = {
              critical: 'bg-red-100 text-red-800',
              high: 'bg-orange-100 text-orange-800',
              medium: 'bg-yellow-100 text-yellow-800',
              low: 'bg-green-100 text-green-800',
            };
            return (
              <div key={severity} className={`p-4 rounded-lg ${colors[severity as keyof typeof colors] || 'bg-gray-100 text-gray-800'}`}>
                <div className="text-2xl font-bold">{count}</div>
                <div className="text-sm capitalize">{severity}</div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Status Distribution */}
      <div className="bg-white p-6 rounded-lg shadow">
        <h3 className="text-lg font-medium text-gray-900 mb-4">Alert Status</h3>
        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-4">
          {Object.entries(summary.alerts_by_status).map(([status, count]) => {
            const colors = {
              open: 'bg-blue-100 text-blue-800',
              acknowledged: 'bg-purple-100 text-purple-800',
              investigating: 'bg-yellow-100 text-yellow-800',
              resolved: 'bg-green-100 text-green-800',
              closed: 'bg-gray-100 text-gray-800',
            };
            return (
              <div key={status} className={`p-4 rounded-lg ${colors[status as keyof typeof colors] || 'bg-gray-100 text-gray-800'}`}>
                <div className="text-2xl font-bold">{count}</div>
                <div className="text-sm capitalize">{status}</div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Recent Alerts */}
      <div className="bg-white p-6 rounded-lg shadow">
        <h3 className="text-lg font-medium text-gray-900 mb-4">Recent Alerts</h3>
        {summary.recent_alerts.length > 0 ? (
          <div className="space-y-3">
            {summary.recent_alerts.slice(0, 5).map((alert) => (
              <div key={alert.alert_id} className="flex items-center justify-between p-3 bg-gray-50 rounded-lg">
                <div className="flex-1">
                  <p className="text-sm font-medium text-gray-900">{alert.title}</p>
                  <p className="text-xs text-gray-600">{alert.alert_type.replace('_', ' ')} • {alert.severity}</p>
                </div>
                <div className="text-right">
                  <span className={`inline-flex items-center px-2 py-1 rounded-full text-xs font-medium ${
                    alert.status === 'open' ? 'bg-blue-100 text-blue-800' :
                    alert.status === 'resolved' ? 'bg-green-100 text-green-800' :
                    'bg-gray-100 text-gray-800'
                  }`}>
                    {alert.status}
                  </span>
                </div>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-gray-500 text-center py-4">No recent alerts</p>
        )}
      </div>

      {/* Pending Escalations */}
      {summary.pending_escalations.length > 0 && (
        <div className="bg-white p-6 rounded-lg shadow">
          <h3 className="text-lg font-medium text-gray-900 mb-4 flex items-center">
            <ClockIcon className="h-5 w-5 text-orange-600 mr-2" />
            Pending Escalations ({summary.pending_escalations.length})
          </h3>
          <div className="space-y-3">
            {summary.pending_escalations.map((alert) => (
              <div key={alert.alert_id} className="flex items-center justify-between p-3 bg-orange-50 border border-orange-200 rounded-lg">
                <div className="flex-1">
                  <p className="text-sm font-medium text-gray-900">{alert.title}</p>
                  <p className="text-xs text-gray-600">
                    {alert.alert_type.replace('_', ' ')} • Priority: {alert.priority_score} • Escalation: {alert.escalation_level}
                  </p>
                </div>
                <div className="text-right">
                  <span className="inline-flex items-center px-2 py-1 rounded-full text-xs font-medium bg-orange-100 text-orange-800">
                    Needs Attention
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Performance Metrics */}
      <div className="bg-white p-6 rounded-lg shadow">
        <h3 className="text-lg font-medium text-gray-900 mb-4">Performance Metrics</h3>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          <div className="text-center">
            <div className="text-2xl font-bold text-gray-900">
              {summary.average_resolution_time ? `${summary.average_resolution_time.toFixed(1)}h` : 'N/A'}
            </div>
            <div className="text-sm text-gray-600">Avg Resolution Time</div>
          </div>
          <div className="text-center">
            <div className="text-2xl font-bold text-gray-900">
              {summary.resolution_rate ? `${(summary.resolution_rate * 100).toFixed(1)}%` : 'N/A'}
            </div>
            <div className="text-sm text-gray-600">Resolution Rate</div>
          </div>
          <div className="text-center">
            <div className="text-2xl font-bold text-gray-900">
              {summary.recent_alerts.filter(a => a.status === 'resolved').length}
            </div>
            <div className="text-sm text-gray-600">Resolved Today</div>
          </div>
        </div>
      </div>
    </div>
  );
}