"use client";

import { useState, useEffect } from 'react';
import { Alert, AlertListResponse } from '@/types';
import { apiClient } from '@/lib/api';
import { format } from 'date-fns';

interface AlertListProps {
  onAlertSelect?: (alert: Alert) => void;
  filters?: {
    status?: string;
    severity?: string;
    alert_type?: string;
    assigned_to?: string;
  };
}

export default function AlertList({ onAlertSelect, filters }: AlertListProps) {
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [totalCount, setTotalCount] = useState(0);

  const fetchAlerts = async () => {
    try {
      setLoading(true);
      const response = await apiClient.getAlerts({
        page,
        page_size: 50,
        ...filters,
      });

      if (response.data) {
        const data = response.data as AlertListResponse;
        setAlerts(data.alerts);
        setTotalPages(data.total_pages);
        setTotalCount(data.total_count);
      } else {
        setError(response.error || 'Failed to fetch alerts');
      }
    } catch (err) {
      setError('Failed to fetch alerts');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAlerts();
  }, [page, filters]);

  const getSeverityColor = (severity: string) => {
    switch (severity) {
      case 'critical': return 'bg-red-100 text-red-800';
      case 'high': return 'bg-orange-100 text-orange-800';
      case 'medium': return 'bg-yellow-100 text-yellow-800';
      case 'low': return 'bg-green-100 text-green-800';
      default: return 'bg-gray-100 text-gray-800';
    }
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'open': return 'bg-blue-100 text-blue-800';
      case 'acknowledged': return 'bg-purple-100 text-purple-800';
      case 'investigating': return 'bg-yellow-100 text-yellow-800';
      case 'resolved': return 'bg-green-100 text-green-800';
      case 'closed': return 'bg-gray-100 text-gray-800';
      default: return 'bg-gray-100 text-gray-800';
    }
  };

  if (loading) {
    return (
      <div className="flex justify-center items-center h-64">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600"></div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-red-50 border border-red-200 rounded-md p-4">
        <p className="text-red-800">{error}</p>
        <button
          onClick={fetchAlerts}
          className="mt-2 px-4 py-2 bg-red-600 text-white rounded-md hover:bg-red-700"
        >
          Retry
        </button>
      </div>
    );
  }

  return (
    <div className="bg-white shadow overflow-hidden sm:rounded-md">
      <div className="px-4 py-5 sm:px-6 border-b border-gray-200">
        <h3 className="text-lg leading-6 font-medium text-gray-900">
          Alerts ({totalCount})
        </h3>
      </div>

      <ul className="divide-y divide-gray-200">
        {alerts.map((alert) => (
          <li
            key={alert.alert_id}
            className="px-4 py-4 hover:bg-gray-50 cursor-pointer"
            onClick={() => onAlertSelect?.(alert)}
          >
            <div className="flex items-center justify-between">
              <div className="flex-1 min-w-0">
                <div className="flex items-center space-x-3">
                  <p className="text-sm font-medium text-gray-900 truncate">
                    {alert.title}
                  </p>
                  <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${getSeverityColor(alert.severity)}`}>
                    {alert.severity}
                  </span>
                  <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${getStatusColor(alert.status)}`}>
                    {alert.status}
                  </span>
                </div>
                <p className="mt-1 text-sm text-gray-600 truncate">
                  {alert.description}
                </p>
                <div className="mt-2 flex items-center text-sm text-gray-500">
                  <span>{alert.alert_type.replace('_', ' ')}</span>
                  {alert.meter_id && (
                    <>
                      <span className="mx-2">•</span>
                      <span>Meter: {alert.meter_id}</span>
                    </>
                  )}
                  {alert.customer_id && (
                    <>
                      <span className="mx-2">•</span>
                      <span>Customer: {alert.customer_id}</span>
                    </>
                  )}
                  <span className="mx-2">•</span>
                  <span>{format(new Date(alert.detected_at), 'MMM dd, yyyy HH:mm')}</span>
                  {alert.assigned_to && (
                    <>
                      <span className="mx-2">•</span>
                      <span>Assigned to: {alert.assigned_to}</span>
                    </>
                  )}
                </div>
              </div>
              <div className="flex-shrink-0">
                <div className="text-right">
                  <p className="text-sm text-gray-900">
                    Priority: {alert.priority_score}
                  </p>
                  <p className="text-sm text-gray-500">
                    Evidence: {alert.evidence_count}
                  </p>
                </div>
              </div>
            </div>
          </li>
        ))}
      </ul>

      {alerts.length === 0 && (
        <div className="text-center py-12">
          <p className="text-gray-500">No alerts found</p>
        </div>
      )}

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="bg-white px-4 py-3 flex items-center justify-between border-t border-gray-200 sm:px-6">
          <div className="flex-1 flex justify-between sm:hidden">
            <button
              onClick={() => setPage(Math.max(1, page - 1))}
              disabled={page === 1}
              className="relative inline-flex items-center px-4 py-2 border border-gray-300 text-sm font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50 disabled:opacity-50"
            >
              Previous
            </button>
            <button
              onClick={() => setPage(Math.min(totalPages, page + 1))}
              disabled={page === totalPages}
              className="ml-3 relative inline-flex items-center px-4 py-2 border border-gray-300 text-sm font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50 disabled:opacity-50"
            >
              Next
            </button>
          </div>
          <div className="hidden sm:flex-1 sm:flex sm:items-center sm:justify-between">
            <div>
              <p className="text-sm text-gray-700">
                Showing page <span className="font-medium">{page}</span> of{' '}
                <span className="font-medium">{totalPages}</span>
              </p>
            </div>
            <div>
              <nav className="relative z-0 inline-flex rounded-md shadow-sm -space-x-px">
                <button
                  onClick={() => setPage(Math.max(1, page - 1))}
                  disabled={page === 1}
                  className="relative inline-flex items-center px-2 py-2 rounded-l-md border border-gray-300 bg-white text-sm font-medium text-gray-500 hover:bg-gray-50 disabled:opacity-50"
                >
                  Previous
                </button>
                <button
                  onClick={() => setPage(Math.min(totalPages, page + 1))}
                  disabled={page === totalPages}
                  className="relative inline-flex items-center px-2 py-2 rounded-r-md border border-gray-300 bg-white text-sm font-medium text-gray-500 hover:bg-gray-50 disabled:opacity-50"
                >
                  Next
                </button>
              </nav>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}