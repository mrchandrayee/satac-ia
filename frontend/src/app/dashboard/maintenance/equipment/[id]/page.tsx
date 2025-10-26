"use client";

import React, { useState, useEffect } from 'react';
import { useParams } from 'next/navigation';
import {
  EquipmentHealthCard,
  RULPredictionCard,
  FailurePredictionCard,
  WorkOrderManager
} from '../../../../../components/predictive-maintenance';
import { EquipmentHealth, EquipmentStatus, RULPrediction, FailurePrediction, MaintenanceHistory } from '../../../../../types';
import { apiClient } from '../../../../../lib/api';

export default function EquipmentDetailPage() {
  const params = useParams();
  const equipmentId = params.id as string;

  const [equipmentHealth, setEquipmentHealth] = useState<EquipmentHealth | null>(null);
  const [equipmentStatus, setEquipmentStatus] = useState<EquipmentStatus | null>(null);
  const [rulPrediction, setRulPrediction] = useState<RULPrediction | null>(null);
  const [failurePrediction, setFailurePrediction] = useState<FailurePrediction | null>(null);
  const [maintenanceHistory, setMaintenanceHistory] = useState<MaintenanceHistory[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState('overview');

  useEffect(() => {
    if (equipmentId) {
      loadEquipmentData();
    }
  }, [equipmentId]);

  const loadEquipmentData = async () => {
    try {
      setLoading(true);
      setError(null);

      // Load all equipment data in parallel
      const [
        healthResponse,
        statusResponse,
        rulResponse,
        failureResponse,
        historyResponse
      ] = await Promise.all([
        apiClient.getEquipmentHealth(equipmentId),
        apiClient.getEquipmentStatus(equipmentId),
        apiClient.getRULPrediction(equipmentId),
        apiClient.getFailurePrediction(equipmentId),
        apiClient.getEquipmentMaintenanceHistory(equipmentId, { limit: 10 })
      ]);

      if (healthResponse.data) {
        setEquipmentHealth(healthResponse.data as EquipmentHealth);
      }
      if (statusResponse.data) {
        setEquipmentStatus(statusResponse.data as EquipmentStatus);
      }
      if (rulResponse.data) {
        setRulPrediction(rulResponse.data as RULPrediction);
      }
      if (failureResponse.data) {
        setFailurePrediction(failureResponse.data as FailurePrediction);
      }
      if (historyResponse.data) {
        setMaintenanceHistory((historyResponse.data as any)?.items || []);
      }

    } catch (err) {
      setError('Failed to load equipment data');
    } finally {
      setLoading(false);
    }
  };

  const tabs = [
    { id: 'overview', label: 'Overview', icon: '📊' },
    { id: 'health', label: 'Health Details', icon: '❤️' },
    { id: 'predictions', label: 'Predictions', icon: '🔮' },
    { id: 'maintenance', label: 'Maintenance', icon: '🔧' },
    { id: 'work-orders', label: 'Work Orders', icon: '📋' },
  ];

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600"></div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-red-100 border border-red-400 text-red-700 px-4 py-3 rounded">
        {error}
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Equipment: {equipmentId}</h1>
          <p className="text-gray-600">Detailed monitoring and maintenance information</p>
        </div>
        <div className="flex space-x-3">
          <button
            onClick={loadEquipmentData}
            className="px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700"
          >
            Refresh Data
          </button>
        </div>
      </div>

      {/* Status Overview */}
      {equipmentStatus && (
        <div className="bg-white rounded-lg shadow-md p-6 border border-gray-200">
          <h2 className="text-lg font-semibold text-gray-900 mb-4">Current Status</h2>
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            <div className="text-center">
              <div className={`text-2xl mb-2 ${
                equipmentStatus.operational_status === 'operational' ? 'text-green-500' :
                equipmentStatus.operational_status === 'maintenance' ? 'text-yellow-500' :
                equipmentStatus.operational_status === 'fault' ? 'text-red-500' : 'text-gray-500'
              }`}>
                {equipmentStatus.operational_status === 'operational' ? '🟢' :
                 equipmentStatus.operational_status === 'maintenance' ? '🟡' :
                 equipmentStatus.operational_status === 'fault' ? '🔴' : '⚪'}
              </div>
              <p className="text-sm font-medium text-gray-900">Operational</p>
              <p className="text-xs text-gray-600 capitalize">{equipmentStatus.operational_status}</p>
            </div>

            <div className="text-center">
              <div className={`text-2xl mb-2 ${
                equipmentStatus.health_score >= 80 ? 'text-green-500' :
                equipmentStatus.health_score >= 60 ? 'text-yellow-500' :
                equipmentStatus.health_score >= 40 ? 'text-orange-500' : 'text-red-500'
              }`}>
                ❤️
              </div>
              <p className="text-sm font-medium text-gray-900">Health Score</p>
              <p className="text-xs text-gray-600">{equipmentStatus.health_score}/100</p>
            </div>

            <div className="text-center">
              <div className="text-2xl mb-2 text-blue-500">⏱️</div>
              <p className="text-sm font-medium text-gray-900">Uptime</p>
              <p className="text-xs text-gray-600">{equipmentStatus.uptime_hours}h</p>
            </div>

            <div className="text-center">
              <div className="text-2xl mb-2 text-green-500">📈</div>
              <p className="text-sm font-medium text-gray-900">Availability</p>
              <p className="text-xs text-gray-600">{equipmentStatus.availability_percent}%</p>
            </div>
          </div>
        </div>
      )}

      {/* Tabs */}
      <div className="border-b border-gray-200">
        <nav className="-mb-px flex space-x-8">
          {tabs.map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`py-2 px-1 border-b-2 font-medium text-sm ${
                activeTab === tab.id
                  ? 'border-blue-500 text-blue-600'
                  : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
              }`}
            >
              <span className="mr-2">{tab.icon}</span>
              {tab.label}
            </button>
          ))}
        </nav>
      </div>

      {/* Tab Content */}
      <div className="mt-6">
        {activeTab === 'overview' && (
          <div className="space-y-6">
            {/* Health Summary */}
            {equipmentHealth && (
              <EquipmentHealthCard
                equipment={equipmentHealth}
                onViewDetails={() => {}}
              />
            )}

            {/* Key Metrics Grid */}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
              {rulPrediction && (
                <RULPredictionCard prediction={rulPrediction} />
              )}

              {failurePrediction && (
                <FailurePredictionCard prediction={failurePrediction} />
              )}

              {/* Maintenance Summary */}
              <div className="bg-white rounded-lg shadow-md p-6 border border-gray-200">
                <h3 className="text-lg font-semibold text-gray-900 mb-4">Maintenance Summary</h3>
                <div className="space-y-3">
                  <div className="flex justify-between">
                    <span className="text-gray-600">Last Maintenance:</span>
                    <span className="font-medium">
                      {equipmentStatus?.last_maintenance
                        ? new Date(equipmentStatus.last_maintenance).toLocaleDateString()
                        : 'N/A'
                      }
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-gray-600">Next Due:</span>
                    <span className="font-medium">
                      {equipmentStatus?.next_maintenance_due
                        ? new Date(equipmentStatus.next_maintenance_due).toLocaleDateString()
                        : 'N/A'
                      }
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-gray-600">Active Anomalies:</span>
                    <span className="font-medium text-red-600">
                      {equipmentHealth?.anomalies.length || 0}
                    </span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}

        {activeTab === 'health' && (
          <div className="space-y-6">
            <h2 className="text-xl font-semibold text-gray-900">Health Details</h2>

            {equipmentHealth && (
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                {/* Component Scores */}
                <div className="bg-white rounded-lg shadow-md p-6 border border-gray-200">
                  <h3 className="text-lg font-semibold text-gray-900 mb-4">Component Health Scores</h3>
                  <div className="space-y-3">
                    {Object.entries(equipmentHealth.component_scores).map(([component, score]) => (
                      <div key={component} className="flex items-center justify-between">
                        <span className="text-gray-700 capitalize">{component.replace(/_/g, ' ')}</span>
                        <div className="flex items-center space-x-2">
                          <div className="w-24 bg-gray-200 rounded-full h-2">
                            <div
                              className={`h-2 rounded-full ${
                                (score as number) >= 80 ? 'bg-green-500' :
                                (score as number) >= 60 ? 'bg-yellow-500' :
                                (score as number) >= 40 ? 'bg-orange-500' : 'bg-red-500'
                              }`}
                              style={{ width: `${score}%` }}
                            />
                          </div>
                          <span className="text-sm font-medium w-8">{score as number}</span>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Anomalies */}
                <div className="bg-white rounded-lg shadow-md p-6 border border-gray-200">
                  <h3 className="text-lg font-semibold text-gray-900 mb-4">Active Anomalies</h3>
                  {equipmentHealth.anomalies.length === 0 ? (
                    <p className="text-gray-500">No active anomalies detected</p>
                  ) : (
                    <div className="space-y-3">
                      {equipmentHealth.anomalies.map((anomaly: any, index: number) => (
                        <div key={index} className="border border-red-200 rounded p-3 bg-red-50">
                          <div className="flex items-start justify-between">
                            <div>
                              <p className="font-medium text-red-900">{anomaly.description}</p>
                              <p className="text-sm text-red-700">Component: {anomaly.component}</p>
                              <p className="text-sm text-red-600">
                                Severity: {anomaly.severity} | Confidence: {(anomaly.confidence * 100).toFixed(1)}%
                              </p>
                            </div>
                            <span className={`px-2 py-1 rounded text-xs font-medium ${
                              anomaly.severity === 'critical' ? 'bg-red-100 text-red-800' :
                              anomaly.severity === 'high' ? 'bg-orange-100 text-orange-800' :
                              anomaly.severity === 'medium' ? 'bg-yellow-100 text-yellow-800' :
                              'bg-blue-100 text-blue-800'
                            }`}>
                              {anomaly.severity}
                            </span>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            )}

            {/* Recommendations */}
            {equipmentHealth?.recommendations && equipmentHealth.recommendations.length > 0 && (
              <div className="bg-white rounded-lg shadow-md p-6 border border-gray-200">
                <h3 className="text-lg font-semibold text-gray-900 mb-4">Recommendations</h3>
                <div className="space-y-2">
                  {equipmentHealth.recommendations.map((rec: string, index: number) => (
                    <div key={index} className="flex items-start space-x-3">
                      <span className="text-blue-500 mt-1">💡</span>
                      <p className="text-gray-700">{rec}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {activeTab === 'predictions' && (
          <div className="space-y-6">
            <h2 className="text-xl font-semibold text-gray-900">Predictions</h2>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              {rulPrediction && (
                <RULPredictionCard prediction={rulPrediction} />
              )}

              {failurePrediction && (
                <FailurePredictionCard prediction={failurePrediction} />
              )}
            </div>

            {(!rulPrediction || !failurePrediction) && (
              <div className="text-center py-8 text-gray-500">
                <div className="text-4xl mb-4">🔮</div>
                <p>Prediction data not available</p>
                <p className="text-sm">Predictions will appear once sufficient sensor data is collected</p>
              </div>
            )}
          </div>
        )}

        {activeTab === 'maintenance' && (
          <div className="space-y-6">
            <h2 className="text-xl font-semibold text-gray-900">Maintenance History</h2>

            {maintenanceHistory.length === 0 ? (
              <div className="text-center py-8 text-gray-500">
                <div className="text-4xl mb-4">🔧</div>
                <p>No maintenance history available</p>
              </div>
            ) : (
              <div className="space-y-4">
                {maintenanceHistory.map((record) => (
                  <div key={record.maintenance_id} className="bg-white rounded-lg shadow-md p-6 border border-gray-200">
                    <div className="flex items-start justify-between mb-4">
                      <div>
                        <h3 className="text-lg font-semibold text-gray-900">{record.description}</h3>
                        <p className="text-sm text-gray-600">ID: {record.maintenance_id}</p>
                      </div>
                      <span className="px-3 py-1 rounded-full text-sm font-medium bg-blue-100 text-blue-800">
                        {record.maintenance_type}
                      </span>
                    </div>

                    <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-4">
                      <div>
                        <span className="text-sm text-gray-600">Scheduled:</span>
                        <div className="font-medium">
                          {new Date(record.scheduled_date).toLocaleDateString()}
                        </div>
                      </div>
                      <div>
                        <span className="text-sm text-gray-600">Actual:</span>
                        <div className="font-medium">
                          {record.actual_start_date
                            ? `${new Date(record.actual_start_date).toLocaleDateString()} - ${new Date(record.actual_end_date!).toLocaleDateString()}`
                            : 'Not completed'
                          }
                        </div>
                      </div>
                      <div>
                        <span className="text-sm text-gray-600">Cost:</span>
                        <div className="font-medium">${record.total_cost.toLocaleString()}</div>
                      </div>
                    </div>

                    {record.work_performed && (
                      <div>
                        <span className="text-sm text-gray-600">Work Performed:</span>
                        <p className="mt-1 text-gray-700">{record.work_performed}</p>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {activeTab === 'work-orders' && (
          <WorkOrderManager equipmentId={equipmentId} />
        )}
      </div>
    </div>
  );
}