'use client';

import { useState, useEffect } from 'react';
import { apiClient } from '@/lib/api';
import type {
  SystemHealthStatus,
  SystemMetrics,
  MonitoringAlert,
  AlertHistory,
  MonitoringStatus
} from '@/types';

type TabType = 'health' | 'metrics' | 'alerts' | 'status';

export default function MonitoringPage() {
  const [activeTab, setActiveTab] = useState<TabType>('health');
  const [healthData, setHealthData] = useState<SystemHealthStatus | null>(null);
  const [metricsData, setMetricsData] = useState<SystemMetrics | null>(null);
  const [alertsData, setAlertsData] = useState<MonitoringAlert[]>([]);
  const [alertHistory, setAlertHistory] = useState<AlertHistory[]>([]);
  const [statusData, setStatusData] = useState<MonitoringStatus | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const tabs = [
    { id: 'health' as TabType, name: 'System Health', icon: '🩺' },
    { id: 'metrics' as TabType, name: 'System Metrics', icon: '📊' },
    { id: 'alerts' as TabType, name: 'Alerts Management', icon: '🚨' },
    { id: 'status' as TabType, name: 'Monitoring Status', icon: '📈' },
  ];

  useEffect(() => {
    loadTabData(activeTab);
  }, [activeTab]);

  const loadTabData = async (tab: TabType) => {
    setLoading(true);
    setError(null);

    try {
      switch (tab) {
        case 'health':
          const healthResponse = await apiClient.getSystemHealth();
          if (healthResponse.data) {
            setHealthData(healthResponse.data as SystemHealthStatus);
          }
          break;
        case 'metrics':
          const metricsResponse = await apiClient.getSystemMetrics();
          if (metricsResponse.data) {
            setMetricsData(metricsResponse.data as SystemMetrics);
          }
          break;
        case 'alerts':
          const [alertsResponse, historyResponse] = await Promise.all([
            apiClient.getMonitoringAlerts(),
            apiClient.getAlertHistory()
          ]);
          if (alertsResponse.data) {
            setAlertsData(Array.isArray(alertsResponse.data) ? alertsResponse.data : []);
          }
          if (historyResponse.data) {
            setAlertHistory(Array.isArray(historyResponse.data) ? historyResponse.data : []);
          }
          break;
        case 'status':
          const statusResponse = await apiClient.getMonitoringStatus();
          if (statusResponse.data) {
            setStatusData(statusResponse.data as MonitoringStatus);
          }
          break;
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load data');
    } finally {
      setLoading(false);
    }
  };

  const handleTriggerHealthCheck = async () => {
    try {
      await apiClient.triggerHealthCheck();
      // Reload health data
      loadTabData('health');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to trigger health check');
    }
  };

  const handleAcknowledgeAlert = async (alertId: string) => {
    try {
      await apiClient.acknowledgeMonitoringAlert(alertId, {
        acknowledged_by: 'current_user', // TODO: Get from auth context
        notes: 'Acknowledged via monitoring dashboard'
      });
      loadTabData('alerts');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to acknowledge alert');
    }
  };

  const handleResolveAlert = async (alertId: string) => {
    try {
      await apiClient.resolveMonitoringAlert(alertId, {
        resolved_by: 'current_user', // TODO: Get from auth context
        resolution: 'Resolved via monitoring dashboard',
        notes: 'Issue has been addressed'
      });
      loadTabData('alerts');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to resolve alert');
    }
  };

  const handleCreateTestAlert = async () => {
    try {
      await apiClient.createTestAlert({
        alert_type: 'system',
        severity: 'low',
        title: 'Test Alert',
        description: 'This is a test alert created from the monitoring dashboard'
      });
      loadTabData('alerts');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create test alert');
    }
  };

  const renderHealthTab = () => (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <h2 className="text-xl font-semibold text-gray-900">System Health Status</h2>
        <button
          onClick={handleTriggerHealthCheck}
          className="btn-primary"
          disabled={loading}
        >
          {loading ? 'Running...' : 'Trigger Health Check'}
        </button>
      </div>

      {healthData && (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          <div className="card">
            <h3 className="text-lg font-semibold text-gray-900 mb-4">Overall Status</h3>
            <div className="space-y-2">
              <div className="flex justify-between">
                <span>Status:</span>
                <span className={`font-semibold ${
                  healthData.status === 'healthy' ? 'text-green-600' :
                  healthData.status === 'degraded' ? 'text-yellow-600' : 'text-red-600'
                }`}>
                  {healthData.status ? healthData.status.toUpperCase() : 'UNKNOWN'}
                </span>
              </div>
              <div className="flex justify-between">
                <span>Uptime:</span>
                <span>{Math.floor(healthData.uptime_seconds / 3600)}h {Math.floor((healthData.uptime_seconds % 3600) / 60)}m</span>
              </div>
              <div className="flex justify-between">
                <span>Version:</span>
                <span>{healthData.version}</span>
              </div>
              <div className="flex justify-between">
                <span>Health Score:</span>
                <span>{healthData.overall_score}/100</span>
              </div>
            </div>
          </div>

          <div className="card md:col-span-2">
            <h3 className="text-lg font-semibold text-gray-900 mb-4">Component Health</h3>
            <div className="space-y-3">
              {healthData.components.map((component, index) => (
                <div key={index} className="flex items-center justify-between p-3 bg-gray-50 rounded-lg">
                  <div className="flex items-center space-x-3">
                    <div className={`w-3 h-3 rounded-full ${
                      component.status === 'healthy' ? 'bg-green-500' :
                      component.status === 'degraded' ? 'bg-yellow-500' : 'bg-red-500'
                    }`} />
                    <span className="font-medium">{component.name}</span>
                  </div>
                  <div className="text-sm text-gray-600">
                    {component.response_time_ms && `${component.response_time_ms}ms`}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );

  const renderMetricsTab = () => (
    <div className="space-y-6">
      <h2 className="text-xl font-semibold text-gray-900">System Metrics</h2>

      {metricsData && (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
          <div className="card">
            <h3 className="text-lg font-semibold text-gray-900 mb-4">CPU Usage</h3>
            <div className="text-3xl font-bold text-blue-600">
              {metricsData.cpu_usage_percent.toFixed(1)}%
            </div>
            <div className="mt-2 text-sm text-gray-600">Current utilization</div>
          </div>

          <div className="card">
            <h3 className="text-lg font-semibold text-gray-900 mb-4">Memory Usage</h3>
            <div className="text-3xl font-bold text-green-600">
              {metricsData.memory_usage_percent.toFixed(1)}%
            </div>
            <div className="mt-2 text-sm text-gray-600">RAM utilization</div>
          </div>

          <div className="card">
            <h3 className="text-lg font-semibold text-gray-900 mb-4">Disk Usage</h3>
            <div className="text-3xl font-bold text-purple-600">
              {metricsData.disk_usage_percent.toFixed(1)}%
            </div>
            <div className="mt-2 text-sm text-gray-600">Storage utilization</div>
          </div>

          <div className="card">
            <h3 className="text-lg font-semibold text-gray-900 mb-4">Active Connections</h3>
            <div className="text-3xl font-bold text-orange-600">
              {metricsData.active_connections}
            </div>
            <div className="mt-2 text-sm text-gray-600">Current connections</div>
          </div>

          <div className="card">
            <h3 className="text-lg font-semibold text-gray-900 mb-4">Network I/O</h3>
            <div className="space-y-2">
              <div className="flex justify-between">
                <span className="text-sm">In:</span>
                <span className="text-sm font-semibold">{(metricsData.network_in_bytes / 1024 / 1024).toFixed(2)} MB</span>
              </div>
              <div className="flex justify-between">
                <span className="text-sm">Out:</span>
                <span className="text-sm font-semibold">{(metricsData.network_out_bytes / 1024 / 1024).toFixed(2)} MB</span>
              </div>
            </div>
          </div>

          <div className="card">
            <h3 className="text-lg font-semibold text-gray-900 mb-4">Request Stats</h3>
            <div className="space-y-2">
              <div className="flex justify-between">
                <span className="text-sm">Total:</span>
                <span className="text-sm font-semibold">{metricsData.request_count}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-sm">Errors:</span>
                <span className="text-sm font-semibold text-red-600">{metricsData.error_count}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-sm">Avg Response:</span>
                <span className="text-sm font-semibold">{metricsData.response_time_avg_ms.toFixed(0)}ms</span>
              </div>
            </div>
          </div>

          <div className="card">
            <h3 className="text-lg font-semibold text-gray-900 mb-4">Database</h3>
            <div className="text-3xl font-bold text-indigo-600">
              {metricsData.database_connections}
            </div>
            <div className="mt-2 text-sm text-gray-600">Active connections</div>
          </div>

          <div className="card">
            <h3 className="text-lg font-semibold text-gray-900 mb-4">Queue Size</h3>
            <div className="text-3xl font-bold text-teal-600">
              {metricsData.queue_size}
            </div>
            <div className="mt-2 text-sm text-gray-600">Pending messages</div>
          </div>
        </div>
      )}
    </div>
  );

  const renderAlertsTab = () => (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <h2 className="text-xl font-semibold text-gray-900">Alerts Management</h2>
        <button
          onClick={handleCreateTestAlert}
          className="btn-secondary"
          disabled={loading}
        >
          Create Test Alert
        </button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="card">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">Active Alerts</h3>
          <div className="space-y-3">
            {alertsData.length === 0 ? (
              <p className="text-gray-500 text-center py-4">No active alerts</p>
            ) : (
              alertsData.map((alert) => (
                <div key={alert.alert_id} className="p-4 border border-gray-200 rounded-lg">
                  <div className="flex items-start justify-between">
                    <div className="flex-1">
                      <div className="flex items-center space-x-2 mb-2">
                        <span className={`px-2 py-1 text-xs font-semibold rounded-full ${
                          alert.severity === 'critical' ? 'bg-red-100 text-red-800' :
                          alert.severity === 'high' ? 'bg-orange-100 text-orange-800' :
                          alert.severity === 'medium' ? 'bg-yellow-100 text-yellow-800' :
                          'bg-blue-100 text-blue-800'
                        }`}>
                          {alert.severity ? alert.severity.toUpperCase() : 'UNKNOWN'}
                        </span>
                        <span className="text-sm text-gray-600">{alert.source}</span>
                      </div>
                      <h4 className="font-medium text-gray-900">{alert.title}</h4>
                      <p className="text-sm text-gray-600 mt-1">{alert.description}</p>
                      <p className="text-xs text-gray-500 mt-2">
                        Detected: {new Date(alert.detected_at).toLocaleString()}
                      </p>
                    </div>
                    <div className="flex space-x-2 ml-4">
                      <button
                        onClick={() => handleAcknowledgeAlert(alert.alert_id)}
                        className="btn-secondary text-xs"
                        disabled={alert.status !== 'active'}
                      >
                        Acknowledge
                      </button>
                      <button
                        onClick={() => handleResolveAlert(alert.alert_id)}
                        className="btn-primary text-xs"
                        disabled={alert.status === 'resolved'}
                      >
                        Resolve
                      </button>
                    </div>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>

        <div className="card">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">Alert History</h3>
          <div className="space-y-3 max-h-96 overflow-y-auto">
            {alertHistory.length === 0 ? (
              <p className="text-gray-500 text-center py-4">No alert history</p>
            ) : (
              alertHistory.slice(0, 10).map((alert) => (
                <div key={alert.alert_id} className="p-3 border border-gray-200 rounded-lg">
                  <div className="flex items-center justify-between">
                    <div className="flex-1">
                      <div className="flex items-center space-x-2 mb-1">
                        <span className={`px-2 py-1 text-xs font-semibold rounded-full ${
                          alert.severity === 'critical' ? 'bg-red-100 text-red-800' :
                          alert.severity === 'high' ? 'bg-orange-100 text-orange-800' :
                          alert.severity === 'medium' ? 'bg-yellow-100 text-yellow-800' :
                          'bg-blue-100 text-blue-800'
                        }`}>
                          {alert.severity}
                        </span>
                        <span className={`px-2 py-1 text-xs font-semibold rounded-full ${
                          alert.status === 'resolved' ? 'bg-green-100 text-green-800' :
                          alert.status === 'acknowledged' ? 'bg-blue-100 text-blue-800' :
                          'bg-gray-100 text-gray-800'
                        }`}>
                          {alert.status}
                        </span>
                      </div>
                      <h4 className="font-medium text-gray-900 text-sm">{alert.title}</h4>
                      <p className="text-xs text-gray-500">
                        {new Date(alert.detected_at).toLocaleString()}
                      </p>
                    </div>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );

  const renderStatusTab = () => (
    <div className="space-y-6">
      <h2 className="text-xl font-semibold text-gray-900">Monitoring System Status</h2>

      {statusData && (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          <div className="card">
            <h3 className="text-lg font-semibold text-gray-900 mb-4">Overall Status</h3>
            <div className="space-y-2">
              <div className="flex justify-between">
                <span>Status:</span>
                <span className={`font-semibold ${
                  statusData.status === 'operational' ? 'text-green-600' :
                  statusData.status === 'degraded' ? 'text-yellow-600' :
                  statusData.status === 'maintenance' ? 'text-blue-600' : 'text-red-600'
                }`}>
                  {statusData.status ? statusData.status.toUpperCase() : 'UNKNOWN'}
                </span>
              </div>
              <div className="flex justify-between">
                <span>Uptime:</span>
                <span>{statusData.uptime_percentage.toFixed(1)}%</span>
              </div>
              <div className="flex justify-between">
                <span>Active Alerts:</span>
                <span className={statusData.active_alerts_count > 0 ? 'text-red-600 font-semibold' : ''}>
                  {statusData.active_alerts_count}
                </span>
              </div>
              <div className="flex justify-between">
                <span>Critical Alerts:</span>
                <span className={statusData.critical_alerts_count > 0 ? 'text-red-600 font-semibold' : ''}>
                  {statusData.critical_alerts_count}
                </span>
              </div>
            </div>
          </div>

          <div className="card md:col-span-2">
            <h3 className="text-lg font-semibold text-gray-900 mb-4">Service Status</h3>
            <div className="space-y-3">
              {statusData.services.map((service, index) => (
                <div key={index} className="flex items-center justify-between p-3 bg-gray-50 rounded-lg">
                  <div className="flex items-center space-x-3">
                    <div className={`w-3 h-3 rounded-full ${
                      service.status === 'up' ? 'bg-green-500' :
                      service.status === 'degraded' ? 'bg-yellow-500' : 'bg-red-500'
                    }`} />
                    <span className="font-medium">{service.name}</span>
                  </div>
                  <div className="text-sm text-gray-600 space-x-4">
                    <span>Uptime: {service.uptime_percentage.toFixed(1)}%</span>
                    <span>Response: {service.response_time_ms}ms</span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );

  return (
    <div className="space-y-6">
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-gray-900">System Monitoring</h1>
        <p className="text-gray-600">Real-time monitoring of system health, metrics, and alerts</p>
      </div>

      {error && (
        <div className="alert alert-error">
          {error}
          <button onClick={() => setError(null)} className="ml-4 btn-secondary">
            Dismiss
          </button>
        </div>
      )}

      <div className="card">
        <nav className="flex space-x-8" aria-label="Tabs">
          {tabs.map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`flex items-center space-x-2 py-2 px-1 border-b-2 font-medium text-sm ${
                activeTab === tab.id
                  ? 'border-blue-500 text-blue-600'
                  : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
              }`}
            >
              <span>{tab.icon}</span>
              <span>{tab.name}</span>
            </button>
          ))}
        </nav>
      </div>

      <div className="card">
        {loading ? (
          <div className="flex items-center justify-center h-64">
            <div className="loading-spinner"></div>
          </div>
        ) : (
          <>
            {activeTab === 'health' && renderHealthTab()}
            {activeTab === 'metrics' && renderMetricsTab()}
            {activeTab === 'alerts' && renderAlertsTab()}
            {activeTab === 'status' && renderStatusTab()}
          </>
        )}
      </div>
    </div>
  );
}