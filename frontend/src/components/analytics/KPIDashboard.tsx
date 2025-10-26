"use client";

import React, { useState, useEffect } from 'react';
import { apiClient } from '@/lib/api';

interface KPIMetric {
  metric: string;
  value: string;
  target: string;
  status: 'good' | 'needs_attention' | 'unknown';
}

interface KPISummary {
  overall_status: string;
  key_metrics: KPIMetric[];
  alerts: string[];
  recommendations: string[];
}

interface NetworkKPIs {
  total_meters: number;
  active_meters: number;
  network_coverage: number;
  communication_quality: number;
  tamper_events: number;
  avg_reading_interval_minutes: number;
  target_coverage: number;
  coverage_status: string;
}

interface ConsumptionKPIs {
  total_consumption_kwh: number;
  average_consumption_kwh: number;
  peak_demand_kw: number;
  minimum_demand_kw: number;
  consumption_variance: number;
  total_readings: number;
  meters_reporting: number;
  load_factor: number;
}

interface QualityKPIs {
  total_readings: number;
  data_completeness: number;
  voltage_quality: number;
  average_voltage: number;
  data_availability: number;
  target_availability: number;
  quality_status: string;
}

interface OperationalKPIs {
  total_alerts: number;
  critical_alerts: number;
  alert_resolution_rate: number;
  avg_resolution_time_hours: number;
  fraud_cases_detected: number;
  confirmed_fraud_cases: number;
  estimated_fraud_loss: number;
  meter_reading_automation: number;
}

interface KPIReportData {
  report_date: string;
  generated_at: string;
  network_performance: NetworkKPIs;
  consumption_metrics: ConsumptionKPIs;
  data_quality: QualityKPIs;
  operational_efficiency: OperationalKPIs;
  summary: KPISummary;
}

interface KPIDashboardProps {
  reportDate?: string;
  timeRange?: string;
}

export default function KPIDashboard({ reportDate, timeRange = '24h' }: KPIDashboardProps) {
  const [kpiData, setKpiData] = useState<KPIReportData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedCategory, setSelectedCategory] = useState<string>('summary');

  useEffect(() => {
    loadKPIData();
  }, [reportDate, timeRange]);

  const loadKPIData = async () => {
    try {
      setLoading(true);
      setError(null);
      
      const response = await apiClient.getKPIReport(reportDate);
      
      if (response.error) {
        setError(response.error);
      } else {
        setKpiData(response.data as KPIReportData);
      }
    } catch (err) {
      setError('Failed to load KPI data');
      console.error('KPI dashboard error:', err);
    } finally {
      setLoading(false);
    }
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'good':
        return 'text-green-600 bg-green-100';
      case 'needs_attention':
        return 'text-yellow-600 bg-yellow-100';
      case 'critical':
        return 'text-red-600 bg-red-100';
      default:
        return 'text-gray-600 bg-gray-100';
    }
  };

  const formatDate = (dateString: string) => {
    return new Date(dateString).toLocaleDateString('en-US', {
      year: 'numeric',
      month: 'long',
      day: 'numeric'
    });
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
        <h3 className="text-lg font-semibold text-gray-900 mb-4">KPI Dashboard</h3>
        <div className="text-center py-8">
          <div className="text-red-500 mb-2">⚠️ Error Loading KPIs</div>
          <p className="text-gray-600 mb-4">{error}</p>
          <button
            onClick={loadKPIData}
            className="px-4 py-2 bg-blue-600 text-white rounded hover:bg-blue-700"
          >
            Retry
          </button>
        </div>
      </div>
    );
  }

  if (!kpiData) {
    return (
      <div className="bg-white rounded-lg shadow p-6">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">KPI Dashboard</h3>
        <div className="text-center py-8 text-gray-500">
          No KPI data available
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
            <h3 className="text-lg font-semibold text-gray-900">KPI Dashboard</h3>
            <p className="text-sm text-gray-600">
              Daily performance report for {formatDate(kpiData.report_date)}
            </p>
          </div>
          <div className="text-right">
            <div className={`inline-flex px-3 py-1 rounded-full text-sm font-medium ${getStatusColor(kpiData.summary.overall_status)}`}>
              {kpiData.summary.overall_status.replace('_', ' ').toUpperCase()}
            </div>
            <div className="text-xs text-gray-500 mt-1">
              Generated: {new Date(kpiData.generated_at).toLocaleString()}
            </div>
          </div>
        </div>

        {/* Key Metrics Overview */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mt-6">
          {kpiData.summary.key_metrics.map((metric, index) => (
            <div key={index} className="border rounded-lg p-4">
              <div className="flex justify-between items-start">
                <div>
                  <div className="text-sm text-gray-600">{metric.metric}</div>
                  <div className="text-2xl font-bold text-gray-900">{metric.value}</div>
                  <div className="text-xs text-gray-500">Target: {metric.target}</div>
                </div>
                <div className={`px-2 py-1 rounded text-xs font-medium ${getStatusColor(metric.status)}`}>
                  {metric.status.replace('_', ' ')}
                </div>
              </div>
            </div>
          ))}
        </div>

        {/* Alerts */}
        {kpiData.summary.alerts.length > 0 && (
          <div className="mt-6 p-4 bg-yellow-50 border border-yellow-200 rounded-lg">
            <div className="text-sm font-medium text-yellow-800 mb-2">⚠️ Attention Required</div>
            <ul className="text-sm text-yellow-700 space-y-1">
              {kpiData.summary.alerts.map((alert, index) => (
                <li key={index}>• {alert}</li>
              ))}
            </ul>
          </div>
        )}
      </div>

      {/* Category Navigation */}
      <div className="bg-white rounded-lg shadow">
        <div className="border-b border-gray-200">
          <nav className="flex space-x-8 px-6">
            {[
              { id: 'summary', name: 'Summary' },
              { id: 'network', name: 'Network' },
              { id: 'consumption', name: 'Consumption' },
              { id: 'quality', name: 'Data Quality' },
              { id: 'operational', name: 'Operations' }
            ].map((category) => (
              <button
                key={category.id}
                onClick={() => setSelectedCategory(category.id)}
                className={`py-4 px-1 border-b-2 font-medium text-sm ${
                  selectedCategory === category.id
                    ? 'border-blue-500 text-blue-600'
                    : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
                }`}
              >
                {category.name}
              </button>
            ))}
          </nav>
        </div>

        <div className="p-6">
          {/* Summary View */}
          {selectedCategory === 'summary' && (
            <div className="space-y-6">
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
                <div className="bg-blue-50 p-4 rounded-lg">
                  <div className="text-2xl font-bold text-blue-600">
                    {kpiData.network_performance.network_coverage.toFixed(1)}%
                  </div>
                  <div className="text-sm text-blue-800">Network Coverage</div>
                </div>
                <div className="bg-green-50 p-4 rounded-lg">
                  <div className="text-2xl font-bold text-green-600">
                    {kpiData.data_quality.data_completeness.toFixed(1)}%
                  </div>
                  <div className="text-sm text-green-800">Data Quality</div>
                </div>
                <div className="bg-purple-50 p-4 rounded-lg">
                  <div className="text-2xl font-bold text-purple-600">
                    {kpiData.operational_efficiency.meter_reading_automation.toFixed(1)}%
                  </div>
                  <div className="text-sm text-purple-800">Automation</div>
                </div>
                <div className="bg-orange-50 p-4 rounded-lg">
                  <div className="text-2xl font-bold text-orange-600">
                    {kpiData.consumption_metrics.total_consumption_kwh.toLocaleString()}
                  </div>
                  <div className="text-sm text-orange-800">Total kWh</div>
                </div>
              </div>

              {kpiData.summary.recommendations.length > 0 && (
                <div className="bg-blue-50 p-4 rounded-lg">
                  <div className="text-sm font-medium text-blue-800 mb-2">💡 Recommendations</div>
                  <ul className="text-sm text-blue-700 space-y-1">
                    {kpiData.summary.recommendations.map((rec, index) => (
                      <li key={index}>• {rec}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}

          {/* Network Performance */}
          {selectedCategory === 'network' && (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              <div className="border rounded-lg p-4">
                <div className="text-sm text-gray-600">Total Meters</div>
                <div className="text-2xl font-bold text-gray-900">
                  {kpiData.network_performance.total_meters.toLocaleString()}
                </div>
              </div>
              <div className="border rounded-lg p-4">
                <div className="text-sm text-gray-600">Active Meters</div>
                <div className="text-2xl font-bold text-green-600">
                  {kpiData.network_performance.active_meters.toLocaleString()}
                </div>
              </div>
              <div className="border rounded-lg p-4">
                <div className="text-sm text-gray-600">Network Coverage</div>
                <div className="text-2xl font-bold text-blue-600">
                  {kpiData.network_performance.network_coverage.toFixed(1)}%
                </div>
                <div className="text-xs text-gray-500">
                  Target: {kpiData.network_performance.target_coverage}%
                </div>
              </div>
              <div className="border rounded-lg p-4">
                <div className="text-sm text-gray-600">Communication Quality</div>
                <div className="text-2xl font-bold text-purple-600">
                  {kpiData.network_performance.communication_quality.toFixed(1)}
                </div>
              </div>
              <div className="border rounded-lg p-4">
                <div className="text-sm text-gray-600">Tamper Events</div>
                <div className="text-2xl font-bold text-red-600">
                  {kpiData.network_performance.tamper_events}
                </div>
              </div>
              <div className="border rounded-lg p-4">
                <div className="text-sm text-gray-600">Avg Reading Interval</div>
                <div className="text-2xl font-bold text-gray-900">
                  {kpiData.network_performance.avg_reading_interval_minutes.toFixed(1)}m
                </div>
              </div>
            </div>
          )}

          {/* Consumption Metrics */}
          {selectedCategory === 'consumption' && (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              <div className="border rounded-lg p-4">
                <div className="text-sm text-gray-600">Total Consumption</div>
                <div className="text-2xl font-bold text-blue-600">
                  {kpiData.consumption_metrics.total_consumption_kwh.toLocaleString()} kWh
                </div>
              </div>
              <div className="border rounded-lg p-4">
                <div className="text-sm text-gray-600">Average Consumption</div>
                <div className="text-2xl font-bold text-green-600">
                  {kpiData.consumption_metrics.average_consumption_kwh.toFixed(2)} kWh
                </div>
              </div>
              <div className="border rounded-lg p-4">
                <div className="text-sm text-gray-600">Peak Demand</div>
                <div className="text-2xl font-bold text-red-600">
                  {kpiData.consumption_metrics.peak_demand_kw.toFixed(2)} kW
                </div>
              </div>
              <div className="border rounded-lg p-4">
                <div className="text-sm text-gray-600">Load Factor</div>
                <div className="text-2xl font-bold text-purple-600">
                  {kpiData.consumption_metrics.load_factor.toFixed(3)}
                </div>
              </div>
              <div className="border rounded-lg p-4">
                <div className="text-sm text-gray-600">Total Readings</div>
                <div className="text-2xl font-bold text-gray-900">
                  {kpiData.consumption_metrics.total_readings.toLocaleString()}
                </div>
              </div>
              <div className="border rounded-lg p-4">
                <div className="text-sm text-gray-600">Meters Reporting</div>
                <div className="text-2xl font-bold text-blue-600">
                  {kpiData.consumption_metrics.meters_reporting.toLocaleString()}
                </div>
              </div>
            </div>
          )}

          {/* Data Quality */}
          {selectedCategory === 'quality' && (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              <div className="border rounded-lg p-4">
                <div className="text-sm text-gray-600">Data Completeness</div>
                <div className="text-2xl font-bold text-green-600">
                  {kpiData.data_quality.data_completeness.toFixed(1)}%
                </div>
              </div>
              <div className="border rounded-lg p-4">
                <div className="text-sm text-gray-600">Voltage Quality</div>
                <div className="text-2xl font-bold text-blue-600">
                  {kpiData.data_quality.voltage_quality.toFixed(1)}%
                </div>
              </div>
              <div className="border rounded-lg p-4">
                <div className="text-sm text-gray-600">Data Availability</div>
                <div className="text-2xl font-bold text-purple-600">
                  {kpiData.data_quality.data_availability.toFixed(1)}%
                </div>
                <div className="text-xs text-gray-500">
                  Target: {kpiData.data_quality.target_availability}%
                </div>
              </div>
              <div className="border rounded-lg p-4">
                <div className="text-sm text-gray-600">Average Voltage</div>
                <div className="text-2xl font-bold text-gray-900">
                  {kpiData.data_quality.average_voltage.toFixed(1)}V
                </div>
              </div>
              <div className="border rounded-lg p-4">
                <div className="text-sm text-gray-600">Total Readings</div>
                <div className="text-2xl font-bold text-gray-900">
                  {kpiData.data_quality.total_readings.toLocaleString()}
                </div>
              </div>
            </div>
          )}

          {/* Operational Efficiency */}
          {selectedCategory === 'operational' && (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              <div className="border rounded-lg p-4">
                <div className="text-sm text-gray-600">Total Alerts</div>
                <div className="text-2xl font-bold text-yellow-600">
                  {kpiData.operational_efficiency.total_alerts}
                </div>
              </div>
              <div className="border rounded-lg p-4">
                <div className="text-sm text-gray-600">Critical Alerts</div>
                <div className="text-2xl font-bold text-red-600">
                  {kpiData.operational_efficiency.critical_alerts}
                </div>
              </div>
              <div className="border rounded-lg p-4">
                <div className="text-sm text-gray-600">Resolution Rate</div>
                <div className="text-2xl font-bold text-green-600">
                  {kpiData.operational_efficiency.alert_resolution_rate.toFixed(1)}%
                </div>
              </div>
              <div className="border rounded-lg p-4">
                <div className="text-sm text-gray-600">Avg Resolution Time</div>
                <div className="text-2xl font-bold text-blue-600">
                  {kpiData.operational_efficiency.avg_resolution_time_hours.toFixed(1)}h
                </div>
              </div>
              <div className="border rounded-lg p-4">
                <div className="text-sm text-gray-600">Fraud Cases</div>
                <div className="text-2xl font-bold text-red-600">
                  {kpiData.operational_efficiency.fraud_cases_detected}
                </div>
              </div>
              <div className="border rounded-lg p-4">
                <div className="text-sm text-gray-600">Reading Automation</div>
                <div className="text-2xl font-bold text-purple-600">
                  {kpiData.operational_efficiency.meter_reading_automation.toFixed(1)}%
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}